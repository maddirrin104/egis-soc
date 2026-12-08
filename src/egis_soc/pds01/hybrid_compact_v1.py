"""V4-Compact: scoped additive development verifier, not frozen V4-AAH."""
from dataclasses import asdict, dataclass

from egis_soc.development_v2 import NLI_LABELS, LABEL_MAP, _probabilities
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events, request_digest

VERSION = 'V4-Compact-development-1'
CONFIG = {'version':VERSION, 'top':.60, 'margin':.15, 'calibrated':False,
          'default_serializer':'multi_evidence', 'fallback_review':'MANDATORY',
          'unknown_loss':'ABSTAIN', 'multi_event_pooling':'FORBIDDEN',
          'selection':'PREDECLARED_BEFORE_FRESH_INFERENCE'}


@dataclass(frozen=True)
class CompactDecision:
    semantic_prediction: str
    abstained: bool
    analyst_review_required: bool
    rule_state: str
    fallback_used: bool
    reason: str
    nli_prediction: str | None

    @property
    def record(self):
        return asdict(self)


class CompactHybrid:
    def __init__(self):
        self.rules = NCARules()

    def evaluate(self, request, serialized=None, logits=None, *, ablation='full'):
        if ablation not in {'full','without_rules','without_nli','without_applicability'}:
            raise ValueError('unknown_ablation')
        def out(pred, abstain, review, state, fallback, reason, nli=None):
            return CompactDecision(pred, abstain, review, state, fallback, reason, nli)
        try:
            checked_events(request)
        except PermissionError as error:
            return out('insufficient',True,True,str(error),False,'SECURITY_GATE')
        if ablation != 'without_nli':
            if serialized is None or serialized.request_sha256 != request_digest(request):
                raise ValueError('matched_serialization_required')
        # A genuine no-rules ablation: no semantic rule is evaluated. Scope,
        # source membership and provenance validation are not semantic rules.
        rule = None if ablation == 'without_rules' else self.rules.evaluate(request)
        state = ('NOT_APPLICABLE' if rule is None or rule.decision_reason == 'RULE_NOT_APPLICABLE'
                 else 'APPLICABLE_' + rule.prediction.upper())
        if ablation == 'without_nli':
            return out(rule.prediction,rule.prediction=='insufficient',rule.review_required,
                       state,False,'NO_NLI_COMPONENT')
        scores = _probabilities(logits) if logits is not None else None
        nli = LABEL_MAP[NLI_LABELS[max(range(3),key=lambda i:logits[i])]] if scores else None
        ordered = sorted(scores.values(),reverse=True) if scores else [0,0]
        strong = ordered[0] >= CONFIG['top'] and ordered[0]-ordered[1] >= CONFIG['margin']
        if rule is not None and rule.prediction == 'contradicted':
            return out('contradicted',False,rule.review_required or nli!='contradicted'
                       or not serialized.eligible,state,False,'DIRECT_REFUTATION',nli)
        if rule is not None and state == 'APPLICABLE_INSUFFICIENT':
            return out('insufficient',True,True,state,False,'APPLICABLE_EVIDENCE_MISSING',nli)
        if rule is not None and rule.prediction == 'supported':
            if strong and nli != 'supported':
                return out('insufficient',True,True,state,False,'RULE_NLI_CONFLICT',nli)
            return out('supported',False,rule.review_required or not serialized.eligible,
                       state,False,'COMPLETE_SOURCE_PROOF',nli)
        if ablation == 'without_applicability':
            return out('insufficient',True,True,state,False,'AGREEMENT_REQUIRES_PROOF',nli)
        if not serialized.eligible or logits is None:
            return out('insufficient',True,True,state,False,serialized.reason,nli)
        if not strong:
            return out('insufficient',True,True,state,False,'NLI_LOW_CONFIDENCE',nli)
        # Full-field retention is necessary but not proof of semantic adequacy.
        # Fallback classification remains explicitly subject to analyst review.
        return out(nli,nli=='insufficient',True,state,True,'REVIEWED_NLI_FALLBACK',nli)
