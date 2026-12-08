"""Opt-in completion of v2: explicit outcome fields and bounded prose fallback."""
import json
from dataclasses import replace
from copy import deepcopy

from egis_soc.pds01 import structured_candidate as base
from egis_soc.pds01.remediation_candidate_v2 import (
    RemediatedFieldRules, RemediatedVerifier, SourceBoundProposition)
from egis_soc.pds01.development_runtime import AcceptedDevelopmentV2
from egis_soc.development_v2 import DevelopmentV2
from egis_soc.summarization.generation import GenerationFailure

VERSION = "remediation-candidate-3"
FIELDS = base.FIELDS | {"Outcome", "Status"}
SCHEMA = deepcopy(base.SCHEMA)
SCHEMA['properties']['claims']['items']['properties']['field']['enum'] = sorted(FIELDS)


class FieldProposition(base.FieldProposition):
    def __post_init__(self):
        if self.field not in FIELDS:
            raise ValueError('unsupported_observed_field')
        checked = base.FieldProposition(
            'Image', self.value, self.host, self.event_code, self.time_utc,
            self.evidence_ids, self.claim_type)
        object.__setattr__(self, 'time_utc', checked.time_utc)


class BoundProposition(SourceBoundProposition):
    def __post_init__(self):
        FieldProposition.__post_init__(self)
        if (len(self.evidence_ids) != 1 or not self.source_ref
                or self.source_ref != self.source_ref.strip()
                or any(c in self.source_ref for c in '\r\n')):
            raise ValueError('unique_source_bound_identity_required')


def natural_text(p):
    """Whole-claim approved verbalization, not an arbitrary text certificate."""
    text = f"On host {p.host}, event {p.event_code} has {p.field} equal to {p.value}"
    if p.time_utc is not None:
        text += f" at {p.time_utc}"
    if isinstance(p, SourceBoundProposition):
        text += f" in record {p.evidence_ids[0]} from {p.source_ref}"
    return text + '.'


def verbalize_event(event, field):
    if field not in FIELDS:
        raise ValueError('unsupported_observed_field')
    text = (f"Evidence {event['evidence_id']} from {event['source_ref']} is a "
            f"{event['provider']} record with event code {event['event_id']} "
            f"on host {event['host']} at {event['timestamp_utc']}.")
    value = event['event_data'].get(field)
    if type(value) in (str, int) and base._line(str(value), maximum=160):
        text += f" It records the {field} field as {value}."
    return text


class CandidateVerbalizedV2(AcceptedDevelopmentV2):
    def __init__(self, backend, propositions):
        super().__init__(backend)
        self.propositions = dict(propositions)

    def predict(self, data, pair):
        p = self.propositions.get(pair.pair_id)
        if p is None:
            return super().predict(data, pair)
        if pair.claim not in (p.text, natural_text(p)) or pair.evidence_ids != p.evidence_ids:
            raise ValueError('whole_claim_binding_mismatch')
        premise = '\n---\n'.join(verbalize_event(data.resolve(eid,
            incident_id=pair.incident_id, tenant_id=pair.tenant_id), p.field)
            for eid in pair.evidence_ids)
        tokenizer = getattr(self.backend, 'tokenizer', None)
        if tokenizer and len(tokenizer(premise, pair.claim, truncation=False)['input_ids']) > 512:
            raise ValueError('candidate_nli_context_exceeded')
        parent = self.backend
        class Renderer:
            def score(_, ignored, hypothesis): return parent.score(premise, hypothesis)
        adapter = DevelopmentV2 if data.source_dataset == 'synthetic' else AcceptedDevelopmentV2
        return adapter(Renderer()).predict(data, pair)


class Verifier(RemediatedVerifier):
    def __init__(self, nli, *, rules=None, policy=None, certificates=None):
        super().__init__(nli, rules=rules, policy=policy)
        self.certificates = dict(certificates or {})

    def compare(self, request):
        v2, v3 = super().compare(request)
        p = self.certificates.get(request.pair.pair_id)
        if (v3.decision_reason == 'NLI_FALLBACK_SUFFICIENCY_UNVERIFIED'
                and p is not None and request.pair.claim == natural_text(p)
                and request.pair.evidence_ids == p.evidence_ids):
            canonical = replace(request, pair=replace(request.pair, claim=p.text))
            proof = RemediatedFieldRules({request.pair.pair_id:p}).evaluate(canonical)
            scores = sorted(v2.nli_scores.values(), reverse=True)
            if (proof.prediction == 'supported' and v2.prediction == 'supported'
                    and not v2.truncated and scores[0] >= self.policy.minimum_top_probability
                    and scores[0]-scores[1] >= self.policy.minimum_margin):
                v3 = replace(v3, prediction='supported', review_required=False,
                             decision_reason='CERTIFIED_WHOLE_CLAIM_NLI_FALLBACK')
        import hashlib
        return v2, replace(v3, policy_version=VERSION,
            policy_sha256=hashlib.sha256((VERSION+self.policy.sha256).encode()).hexdigest())


def parse_model_output(response_text, fixed_ids):
    data = base._json_object(response_text)
    # Reuse exact historical root/shape/citation checks without weakening them.
    surrogate = deepcopy(data)
    for row in surrogate.get('claims', []):
        if isinstance(row, dict) and row.get('field') in {'Outcome','Status'}:
            row['field'] = 'Image'
    if type(surrogate.get('claims')) is not list or len(surrogate['claims']) > 3:
        raise ValueError('invalid_structured_generation_root')
    rows = surrogate['claims']
    base.parse_model_output(json.dumps({**surrogate, 'claims': []}), fixed_ids)
    for row in rows:
        base.parse_model_output(json.dumps({'claims':[row], 'uncertainties':[]}), fixed_ids)
    claims = tuple(FieldProposition(row['field'], row['value'], row['host'],
        row['event_code'], row['time_utc'], tuple(row['evidence_ids']), row['claim_type'])
        for row in data['claims'])
    if len(set(claims)) != len(claims):
        raise ValueError('duplicate_structured_claim')
    return claims, tuple(data['uncertainties'])


def prompt_events(events):
    if not 1 <= len(events) <= 3:
        raise ValueError('candidate_context_requires_one_to_three_events')
    rows = [dict(evidence_id=e['evidence_id'], event_code=e['event_id'], host=e['host'],
        timestamp_utc=e['timestamp_utc'], provider=e['provider'], fields={
            k:str(v) for k in sorted(FIELDS) if (v:=e['event_data'].get(k)) is not None
            and type(v) in (str,int) and base._line(str(v),maximum=160)}) for e in events]
    text = 'Choose up to three source-exact observed_field claims. Use only these incident-scoped records: '+json.dumps(rows,sort_keys=True)
    if len(text)>6000: raise ValueError('candidate_prompt_budget_exceeded')
    return text


class StructuredOllamaBackend(base.StructuredOllamaBackend):
    def _request(self, path, **kwargs):
        payload = kwargs.get('payload')
        if path == '/api/generate' and payload is not None:
            payload = dict(payload)
            payload['format'] = SCHEMA
            kwargs['payload'] = payload
        return super()._request(path, **kwargs)
