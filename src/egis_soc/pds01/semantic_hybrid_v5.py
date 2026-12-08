"""V5-SEH additive REVIEW-ONLY candidate, not original fine-tuned V5/RQ1.

One predeclared source-proof/conflict policy. No probability threshold is fitted
to AI references. Calibration/independent validation remain required for adoption.
"""
from dataclasses import dataclass,asdict
import re

from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,SemanticVerdict,verify_representation,LABELS
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules

VERSION='V5-SEH-development-1'
CONFIG={'version':VERSION,'confidence_calibration':'UNAVAILABLE_REVIEW_ONLY',
        'representation':'compact',
        'mandatory_analyst_review':True,'automatic_admission':False,
        'policy':'FULL_SOURCE_PROOF_PRECEDENCE_REFUTATION_GUARD_CONFLICT_ABSTENTION',
        'semantic_fallback':'NOT_APPLICABLE_ONLY_COMPLETE_NONTRUNCATED_BOUND_INPUT',
        'threshold_fit':False,'strategy_search':False}


@dataclass(frozen=True)
class BoundSemantic:
    request: object
    representation: object
    verdict: SemanticVerdict

    def __post_init__(self):
        verify_representation(self.request,self.representation)
        if (not isinstance(self.verdict,SemanticVerdict) or self.verdict.verdict not in LABELS
                or type(self.verdict.abstained) is not bool
                or type(self.verdict.analyst_review_required) is not bool):
            raise ValueError('typed_bound_semantic_result_required')


@dataclass(frozen=True)
class HybridDecision:
    semantic_prediction: str
    abstained: bool
    analyst_review_required: bool
    rule_state: str
    fallback_used: bool
    fallback_invoked: bool
    reason: str
    calibration_status: str='UNAVAILABLE_REVIEW_ONLY'
    automatic_admissible: bool=False

    @property
    def record(self):return asdict(self)


class SemanticHybrid:
    def __init__(self,selected_spec:ModelSpec):
        self.selected_spec=selected_spec
        self.rules=NCARules()

    def evaluate(self,request,bound=None,*,ablation='full'):
        if ablation not in {'full','without_rules','without_semantic','without_applicability'}:
            raise ValueError('predeclared_ablation_required')
        def out(pred,abstain,state,reason,used=False,invoked=False):
            return HybridDecision(pred,abstain,True,state,used,invoked,reason)
        try:checked_events(request)
        except PermissionError as error:return out('insufficient',True,str(error),'SECURITY_GATE')
        mentioned=set(re.findall(r'\bREAL-EV3-[A-Z2-7]+\b',request.pair.claim))
        if mentioned-set(request.pair.evidence_ids):
            return out('insufficient',True,'BINDING_FAILED','CLAIM_REFERENCES_UNSUPPLIED_CANONICAL_RECORD')
        if ablation!='without_semantic':
            if not isinstance(bound,BoundSemantic) or bound.request is not request:
                raise ValueError('same_request_semantic_binding_required')
            verify_representation(request,bound.representation)
            if bound.representation.mode!=CONFIG['representation']:
                raise ValueError('selected_representation_required')
            semantic=bound.verdict
            if (semantic.model_id!=self.selected_spec.model_id or semantic.revision!=self.selected_spec.revision):
                raise ValueError('selected_model_revision_required')
        else:semantic=None
        rule=None if ablation=='without_rules' else self.rules.evaluate(request)
        state=('NOT_APPLICABLE' if rule is None or rule.decision_reason=='RULE_NOT_APPLICABLE'
               else 'APPLICABLE_'+rule.prediction.upper())
        if ablation=='without_semantic':
            return out(rule.prediction,rule.prediction=='insufficient',state,'RULE_COMPONENT_ONLY_NO_SEMANTIC_RESULT_READ')
        if rule is not None and rule.prediction=='contradicted':
            return out('contradicted',False,state,'FULL_SOURCE_REFUTATION_PRECEDENCE')
        if rule is not None and state=='APPLICABLE_INSUFFICIENT':
            return out('insufficient',True,state,'APPLICABLE_DECISIVE_EVIDENCE_MISSING')
        available=(semantic.token_diagnostics.get('model_called') is True
                   and not semantic.token_diagnostics.get('truncated',False) and not semantic.abstained)
        if rule is not None and rule.prediction=='supported':
            if available and semantic.verdict=='contradicted':
                return out('insufficient',True,state,'SOURCE_SEMANTIC_CONFLICT')
            if ablation=='without_applicability' and (not available or semantic.verdict!='supported'):
                return out('insufficient',True,state,'AGREEMENT_REQUIRED_ABLATION')
            return out('supported',False,state,'FULL_WHOLE_CLAIM_SOURCE_PROOF')
        if ablation=='without_applicability':
            return out('insufficient',True,state,'NO_APPLICABLE_PROOF_NO_FALLBACK_ABLATION')
        if mentioned and self.selected_spec.provider=='hf':
            return out('insufficient',True,'BINDING_FAILED','OPAQUE_ID_NOT_MODEL_VISIBLE_NO_SOURCE_PROOF',invoked=True)
        if not available:
            return out('insufficient',True,state,'SEMANTIC_UNAVAILABLE_OR_ABSTAINED',invoked=True)
        # No uncalibrated confidence voting or invented sufficiency certificate.
        # The class is a review-only semantic hypothesis,not automatic support.
        return out(semantic.verdict,False,state,'BOUND_SEMANTIC_FALLBACK_MANDATORY_REVIEW',used=True,invoked=True)
