"""Private, source-grounded PDS-01 review proposals; never human gold."""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import asdict

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.public_xml_boundary_preview import parse_xml_event, preview_direct_xml_lines


_PREFERRED_CODES = (1, 11, 13, 3, 22, 10, 23, 7, 12, 17)
_REVIEW_FIELDS = frozenset({
    "Image", "ParentImage", "CommandLine", "TargetFilename", "TargetObject",
    "DestinationIp", "DestinationPort", "SourceIp", "User", "ProcessGuid",
    "ParentProcessGuid",
})


def validate_artifact_review_packet(
    content: bytes, *, trusted_sha256: str, artifact_key: str,
    group_key: str, artifact_sha256: str,
) -> dict[str, object]:
    """Check a pinned private proposal without reading its raw source.

    This verifies structural provenance and pending status only. It cannot
    establish the truth of a source event, incident boundary or label.
    """
    if (type(content) is not bytes or type(trusted_sha256) is not str
            or hashlib.sha256(content).hexdigest() != trusted_sha256):
        raise ValueError("review_packet_hash_mismatch")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_review_key")
            result[key] = value
        return result

    try:
        packet = json.loads(content.decode("utf-8"), object_pairs_hook=unique)
        if type(packet) is not dict or canonical_bytes(packet) + b"\n" != content:
            raise ValueError("noncanonical_review_packet")
        proposals = packet["candidate_proposals"]
        if (packet["version"] != "pds01-scenario-review-proposal-1"
                or packet["artifact_key"] != artifact_key
                or packet["group_key"] != group_key
                or packet["artifact_sha256"] != artifact_sha256
                or packet["owner_review_status"] != "PENDING_OWNER_REVIEW"
                or packet["gold_status"] != "NOT_GOLD"
                or packet["incident_boundary_status"] != "PENDING_OWNER_REVIEW"
                or packet["observed_span_is_incident_boundary"] is not False
                or type(proposals) is not list
                or packet["candidate_proposal_count"] != len(proposals)
                or type(packet["parsed_event_count"]) is not int
                or packet["parsed_event_count"] < len(proposals)):
            raise ValueError("invalid_review_packet_status_or_count")
        seen_refs: set[str] = set()
        seen_ordinals: set[int] = set()
        for item in proposals:
            locator = item["exact_locator"]
            reference = ("PDS01-LOC3-" + base64.b32encode(
                hashlib.sha256(canonical_bytes(locator)).digest()
            ).decode("ascii").rstrip("="))
            pair = item["candidate_pair"]
            if (locator["artifact_key"] != artifact_key
                    or locator["artifact_sha256"] != artifact_sha256
                    or locator["repository_path"] != packet["repository_path"]
                    or type(locator["ordinal"]) is not int
                    or not 1 <= locator["ordinal"] <= packet["parsed_event_count"]
                    or item["provisional_source_ref"] != reference
                    or pair["fixed_evidence_refs"] != [reference]
                    or pair["status"] != "AI_PROPOSED"
                    or pair["suggested_label"] not in {
                        "supported", "contradicted", "insufficient"}
                    or item["criticality"] != "PENDING_OWNER_REVIEW"
                    or reference in seen_refs
                    or locator["ordinal"] in seen_ordinals):
                raise ValueError("invalid_review_proposal")
            seen_refs.add(reference)
            seen_ordinals.add(locator["ordinal"])
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError("malformed_review_packet") from exc
    return {
        "artifact_key": artifact_key,
        "group_key": group_key,
        "parsed_event_count": packet["parsed_event_count"],
        "candidate_proposal_count": len(proposals),
        "owner_review_status": packet["owner_review_status"],
        "gold_status": packet["gold_status"],
    }


def build_artifact_review_packet(
    raw: bytes, *, artifact_key: str, group_key: str, repository_path: str,
    artifact_sha256: str, audit_head_sha256: str,
) -> dict[str, object]:
    """Build deterministic AI proposals from exact bytes already access-logged.

    The caller owns custody and audit gates. This function cannot approve an
    incident boundary, label, criticality, original run or Environment A use.
    """
    if hashlib.sha256(raw).hexdigest() != artifact_sha256:
        raise ValueError("review_artifact_hash_mismatch")
    rows = preview_direct_xml_lines(raw)
    ordered = sorted(rows, key=lambda item: (item.event_time_utc, item.ordinal))
    chosen = []
    seen_codes: set[int] = set()
    for code in _PREFERRED_CODES:
        for item in ordered:
            if item.event_code == code and code not in seen_codes:
                chosen.append(item)
                seen_codes.add(code)
                break
        if len(chosen) >= 10:
            break
    if len(chosen) < 5:
        for item in ordered:
            if item not in chosen:
                chosen.append(item)
            if len(chosen) >= 5:
                break
    chosen.sort(key=lambda item: (item.event_time_utc, item.ordinal))
    proposals: list[dict[str, object]] = []
    for item in chosen:
        exact = raw[item.byte_offset:item.byte_offset + item.byte_length]
        parsed = parse_xml_event(exact)
        locator = {
            "artifact_key": artifact_key, "repository_path": repository_path,
            "artifact_sha256": artifact_sha256,
            **asdict(item), "timestamp_original": parsed.timestamp_original,
            "timestamp_precision_digits": parsed.timestamp_precision_digits,
        }
        locator_digest = hashlib.sha256(canonical_bytes(locator)).digest()
        reference = ("PDS01-LOC3-" + base64.b32encode(locator_digest)
                     .decode("ascii").rstrip("="))
        observed = {name: value[:512] for name, value in parsed.event_data.items()
                    if name in _REVIEW_FIELDS and value}
        claim = (f"At {item.event_time_utc}, the source recorded Event "
                 f"{item.event_code} on host {parsed.computer}.")
        proposals.append({
            "provisional_source_ref": reference,
            "exact_locator": locator,
            "observed_fields_for_private_review": observed,
            "candidate_fact": claim,
            "candidate_pair": {
                "claim": claim, "fixed_evidence_refs": [reference],
                "suggested_label": "supported",
                "rationale": "Exact System EventID, Computer and TimeCreated in the cited XML slice; owner must verify relevance and support.",
                "status": "AI_PROPOSED",
            },
            "criticality": "PENDING_OWNER_REVIEW",
            "observability": "source_event_visible",
        })
    return {
        "version": "pds01-scenario-review-proposal-1",
        "group_key": group_key, "artifact_key": artifact_key,
        "repository_path": repository_path,
        "artifact_sha256": artifact_sha256,
        "source_audit_head_sha256": audit_head_sha256,
        "original_run_id": "UNKNOWN",
        "lineage_component": "PDS01-ATTACK_RANGE-UNRESOLVED",
        "allowed_population": "scenario_scoped_development_v1_train_designated_pilot_only",
        "incident_boundary_status": "PENDING_OWNER_REVIEW",
        "observed_span_is_incident_boundary": False,
        "observed_first_utc": min(item.event_time_utc for item in rows),
        "observed_last_utc": max(item.event_time_utc for item in rows),
        "parsed_event_count": len(rows),
        "candidate_proposal_count": len(proposals),
        "owner_review_status": "PENDING_OWNER_REVIEW",
        "gold_status": "NOT_GOLD",
        "source_text_is_untrusted": True,
        "candidate_proposals": proposals,
        "known_gaps": [
            "Original-run and collector lineage unverified",
            "Scenario/tenant/triage/incident boundary and full membership unreviewed",
            "Artifact-specific A rights/privacy and D-020 decision absent",
            "No production REAL-EV3 allocation or W1 IncidentBundle",
            "No human criticality or S/C/I approval",
        ],
    }
