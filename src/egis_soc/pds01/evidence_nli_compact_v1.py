"""Loss-audited evidence serialization; pinned model, never a source of facts.

Aliases are model-facing only. Exact IDs, source values and provenance remain
in an immutable audit sidecar. Unknown relevance is NOT certified sufficiency.
No trimming inside a field or claim, no top-k evidence discard, no per-event
entailment pooling for multi-event claims.
"""
from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import re

from egis_soc.development.contract import VerifierInput
from egis_soc.development_retrieval import _passage

VERSION = 'evidence-nli-compact-1'
MAX_TOKENS = 512
# Always preserve identity, temporal and relationship/context fields, including
# command lines: lexical selection alone cannot certify their irrelevance.
CONTEXT = re.compile(r'host|time|date|process|parent|guid|user|account|image|command|'
                     r'outcome|status|result|source|dest|target|logon|event|provider|channel', re.I)
SENSITIVE = re.compile(r'\b(?:no|not|never|without|before|after|all|every|only|none)\b', re.I)


def plain(value):
    if isinstance(value, Mapping):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


def digest(value):
    return hashlib.sha256(json.dumps(plain(value), sort_keys=True, ensure_ascii=False,
                                    allow_nan=False).encode()).hexdigest()


def checked_events(request):
    if not isinstance(request, VerifierInput):
        raise ValueError('verified_request_required')
    if (set(request.citation_ids) != set(request.pair.evidence_ids)
            or not request.citation_ids or not all(c.valid for c in request.citation_checks)):
        raise PermissionError('SCOPE_VIOLATION')
    events = tuple(request.data.resolve(eid, incident_id=request.pair.incident_id,
                                       tenant_id=request.pair.tenant_id)
                   for eid in request.pair.evidence_ids)
    if any(not e.get('source_ref') or (request.data.source_dataset == 'PDS-01'
                                      and not e.get('raw_sha256')) for e in events):
        raise PermissionError('BINDING_FAILED')
    return events


@dataclass(frozen=True)
class Serialization:
    mode: str
    premise: str
    chunks: tuple[str, ...]
    audit_json: str
    pair_tokens: int
    hypothesis_tokens: int
    fits: bool
    complete: bool
    reason: str
    request_sha256: str

    @property
    def eligible(self):
        return self.fits and self.complete


def request_digest(request):
    return digest({'claim': request.pair.claim, 'incident': request.pair.incident_id,
                   'tenant': request.pair.tenant_id, 'events': checked_events(request)})


def serialize(request, tokenizer, mode='compact'):
    if mode not in {'original', 'compact', 'claim_aware', 'multi_evidence'}:
        raise ValueError('unknown_serializer')
    events = checked_events(request)
    claim = request.pair.claim
    aliases = []; omitted = []; blocks = []; retained = 0; total = 0
    common = {}
    if mode == 'multi_evidence' and len(events) > 1:
        # Lossless factoring, not voting: only identical key/type/value pairs
        # present in EVERY record can be expressed once as common context.
        first = dict(events[0]['event_data'])
        common = {k:v for k,v in first.items() if all(k in e['event_data']
                  and type(e['event_data'][k]) is type(v) and e['event_data'][k] == v
                  for e in events[1:])}
    def render(k, v):
        # JSON value encoding is reversible and preserves negation/whitespace,
        # unlike natural-language verbalization or value normalization.
        return k + '=' + json.dumps(plain(v), ensure_ascii=False, separators=(',', ':'))
    if common:
        blocks.append('Common fields for ALL cited records:\n' + '\n'.join(render(k,v) for k,v in sorted(common.items())))
    for index, event in enumerate(events, 1):
        aliases.append({'alias': f'E{index}', 'event': plain(event), 'sha256': digest(event)})
        if mode == 'original':
            blocks.append(_passage(event)); continue
        fields = {k: event[k] for k in ('timestamp_utc','host','provider','channel','event_id') if k in event}
        # Keep namespace separation, even where top-level and event_data names
        # differ only in capitalization. Never silently overwrite a conflict.
        lines = [f'E{index}', *(render(k,v) for k,v in fields.items())]
        for k,v in sorted(event['event_data'].items()):
            total += 1
            if k in common:
                retained += 1; continue
            selected = (mode != 'claim_aware' or CONTEXT.search(k) or k.casefold() in claim.casefold()
                        or str(v).casefold() in claim.casefold() or SENSITIVE.search(str(v)))
            if selected:
                lines.append(render('data.' + k, v)); retained += 1
            else:
                omitted.append({'alias':f'E{index}', 'field':k, 'value_sha256':digest(v),
                                'reason':'LEXICALLY_UNSELECTED_NOT_PROVEN_IRRELEVANT'})
        blocks.append('\n'.join(lines))
    premise = '\n---\n'.join(blocks)
    pair_tokens = len(tokenizer(premise, claim, truncation=False)['input_ids'])
    hypothesis_tokens = len(tokenizer(claim, add_special_tokens=False)['input_ids'])
    # Explicit reservation of full hypothesis + actual pair special tokens.
    premise_budget = MAX_TOKENS - hypothesis_tokens - tokenizer.num_special_tokens_to_add(pair=True)
    fits = pair_tokens <= MAX_TOKENS and premise_budget >= 0
    complete = not omitted
    reason = ('HYPOTHESIS_OVER_BUDGET' if premise_budget < 0 else
              'JOINT_EVIDENCE_OVER_BUDGET' if not fits else
              'SUPPORT_OR_CONFLICT_LOSS_UNVERIFIED' if not complete else 'LOSSLESS_WITHIN_BUDGET')
    chunks = []
    # Chunking is diagnostics only if the JOINT representation does not fit.
    # A split must not imply that temporal/relational semantics were preserved.
    current = ''
    for block in blocks:
        candidate = current + ('\n---\n' if current else '') + block
        if current and len(tokenizer(candidate, claim, truncation=False)['input_ids']) > MAX_TOKENS:
            chunks.append(current); current = block
        else:
            current = candidate
    if current:
        chunks.append(current)
    audit = {'version':VERSION, 'mode':mode, 'aliases':aliases, 'omitted':omitted,
             'field_values_total':total, 'field_values_retained':retained,
             'premise_budget':premise_budget, 'original_hypothesis_sha256':digest(claim),
             'scope':{'incident':request.pair.incident_id,'tenant':request.pair.tenant_id},
             'supporting_span_retention':'ALL_SOURCE_FIELDS' if complete and fits else 'UNVERIFIED_ABSTAIN',
             'joint_context_preserved':fits, 'semantic_sufficiency':'NOT_PROVEN_BY_SERIALIZATION'}
    return Serialization(mode, premise, tuple(chunks), json.dumps(audit, ensure_ascii=False),
                         pair_tokens, hypothesis_tokens, fits, complete, reason, request_digest(request))


def score_serialization(request, serialized, backend):
    if serialized.request_sha256 != request_digest(request):
        raise ValueError('SERIALIZATION_BINDING_MISMATCH')
    if serialized != serialize(request, backend.tokenizer, serialized.mode):
        raise ValueError('SERIALIZATION_CONTENT_DRIFT')
    # Model inputs never rely on the backend's silent truncation.
    if not serialized.fits:
        return None
    if len(backend.tokenizer(serialized.premise, request.pair.claim,
                             truncation=False)['input_ids']) != serialized.pair_tokens:
        raise ValueError('TOKENIZER_OR_SERIALIZATION_DRIFT')
    logits, truncated = backend.score(serialized.premise, request.pair.claim)
    if truncated:
        raise ValueError('UNEXPECTED_BACKEND_TRUNCATION')
    return logits
