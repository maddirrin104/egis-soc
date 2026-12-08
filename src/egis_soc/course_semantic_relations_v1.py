
"""Whole-claim checks for limited, unambiguous source relations."""
from dataclasses import dataclass
from itertools import combinations
import ntpath
import re

from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_scoped_proof_v2 import compare_observed
from egis_soc.course_semantic_verifier_v1 import observed_value, same_clock
from egis_soc.pds01.semantic_rules_v6 import SYSMON

VALUE = r'(?:"[^"\r\n]{1,128}"|[A-Za-z0-9_./:\\-]{1,128})'
OPERAND = r"[\w.-]+"
BEGIN = r"(?:started|began|got underway)"
FILE = r"(?:was created|appeared)"
VERB = rf"(?:{BEGIN}|{FILE})"
ORDER = re.compile(rf"(?P<left>{OPERAND}) (?P<verb>{VERB}) "
                   rf"(?P<order>before|after|ahead of|earlier than|later than) "
                   rf"(?P<both>both )?(?P<right>{OPERAND})(?: (?P<right_verb>{VERB}))?"
                   rf"(?: and (?P<end>{OPERAND})(?: (?P<end_verb>{VERB}))?)?", re.I)
ALREADY = re.compile(rf"by the time (?P<right>{OPERAND}) (?P<right_verb>{VERB}), "
                     rf"(?P<left>{OPERAND}) had already (?P<verb>{VERB})", re.I)
BETWEEN = re.compile(rf"(?P<left>{OPERAND}) (?P<verb>{VERB}) between "
                     rf"(?P<right>{OPERAND}) and (?P<end>{OPERAND})", re.I)
MODULE_ROLES = re.compile(
    rf"(?:in (?:this|the (?:cited|recorded)) (?:module )?load, )?the module was "
    rf"(?P<module>{VALUE}) and its (?:host |loading )?process was (?P<owner>{VALUE})", re.I)
MODULE_PASSIVE = re.compile(
    rf"(?P<module>{VALUE}) was loaded by (?P<owner>{VALUE})", re.I)
PATH = re.compile(
    rf"(?:the )?(?:full |absolute )?(?:path|file path) of (?:this|the (?:cited|recorded)) "
    rf"(?:loaded module|module load) (?:was|is) (?P<path>{VALUE})", re.I)


@dataclass(frozen=True)
class Witness:
    verdict: str
    reason: str
    evidence_ids: tuple[str, ...]


def unique_clock_aliases(events):
    if (not 2 <= len(events) <= 4 or not same_clock(events)
            or len({event["source_ref"] for event in events}) != len(events)):
        return {}
    names = {}
    for event in events:
        if event["provider"] != SYSMON:
            continue
        role = {1: "Image", 11: "TargetFilename"}.get(event["event_id"])
        if role is None or not (value := observed_value(event, role)):
            continue
        base = ntpath.basename(value).casefold()
        for alias in {base, ntpath.splitext(base)[0]}:
            names.setdefault(alias, []).append(event)
    return {alias: matches[0] for alias, matches in names.items() if len(matches) == 1}


def temporal(text, events):
    match = ALREADY.fullmatch(text) or BETWEEN.fullmatch(text) or ORDER.fullmatch(text)
    if not match:
        return None
    aliases = unique_clock_aliases(events)
    groups = match.groupdict()
    selected = [aliases.get(groups[name].casefold()) for name in ("left", "right", "end")
                if groups.get(name) is not None]
    if any(event is None for event in selected):
        return None
    ids = tuple(event["evidence_id"] for event in selected)
    if len(ids) != len(set(ids)):
        return None
    # A claim that refers to a filename as a process, or vice versa, is not a
    # bound temporal proposition. Bare comparands inherit the explicit verb.
    if groups.get("both") and len(selected) != 3:
        return None
    primary = groups["verb"]
    verbs = (primary, groups.get("right_verb") or primary, groups.get("end_verb") or primary)
    if any(event["event_id"] != (11 if re.fullmatch(FILE, verb, re.I) else 1)
           for event, verb in zip(selected, verbs)):
        return None
    try:
        times = [clock(event["timestamp_utc"]) for event in selected]
    except (ValueError, OverflowError):
        return None
    if any(a == b for a, b in combinations(times, 2)):
        return None  # Equal recorded precision cannot resolve actual ordering.
    order = groups.get("order", "before").casefold()
    if match.re is BETWEEN:
        if not times[1] < times[2]:
            return None
        holds = times[1] < times[0] < times[2]
    elif order in {"before", "ahead of", "earlier than"}:
        holds = all(times[0] < other for other in times[1:])
    else:
        holds = all(times[0] > other for other in times[1:])
    return Witness("supported" if holds else "contradicted", "SOURCE_NAMED_EVENT_ORDER", ids)


def exact_module(text, events):
    # Explicit source-bound claims can refute a single-valued role. A bare
    # loading assertion without an event anchor is not refuted by one other
    # module or process being present.
    if len(events) != 1 or events[0]["provider"] != SYSMON or events[0]["event_id"] != 7:
        return None
    event, = events
    match = MODULE_ROLES.fullmatch(text)
    path = None if match else PATH.fullmatch(text)
    if path:
        asserted = path["path"].strip('"')
        actual = observed_value(event, "ImageLoaded")
        if not ntpath.isabs(asserted) or not actual or not ntpath.isabs(actual):
            return None
        values = (compare_observed("ImageLoaded", actual, asserted),)
    elif match:
        values = tuple(compare_observed(field, observed_value(event, field), match[key].strip('"'))
                       for field, key in (("ImageLoaded", "module"), ("Image", "owner")))
    elif passive := MODULE_PASSIVE.fullmatch(text):
        values = tuple(compare_observed(field, observed_value(event, field), passive[key].strip('"'))
                       for field, key in (("ImageLoaded", "module"), ("Image", "owner")))
        if values != (True, True):
            return None
    else:
        return None
    if None in values:
        return None
    verdict = "supported" if all(values) else "contradicted"
    return Witness(verdict, "SOURCE_EXACT_MODULE_OWNER_OR_PATH", (event["evidence_id"],))


def prove(claim, events):
    text = claim.strip().removesuffix(".")
    return temporal(text, events) or exact_module(text, events)
