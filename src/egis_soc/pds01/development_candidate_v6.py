"""Opt-in review-only V6-dev with two fixed evidence views and explicit fusion.

No training, frozen runtime edits, threshold fitting or automatic admission.
"""
from dataclasses import asdict, dataclass
import json
import time

from egis_soc.pds01.evidence_nli_compact_v1 import checked_events, request_digest, plain
from egis_soc.pds01.semantic_verifier_v1 import HFVerifier, SemanticVerdict, representation
from egis_soc.pds01.semantic_rules_v6 import SemanticRules, EVENT_ACTIONS, SYSMON, SECURITY

VERSION='V6-dev-1'
CONFIG={'version':VERSION,'mandatory_analyst_review':True,'automatic_admission':False,
        'calibration':'UNAVAILABLE','threshold_fit':False,'representations':['compact','structured'],
        'policy':'TYPED_SOURCE_PROOF_CONFLICT_REVIEW_NO_MISSING_TO_CONTRADICTION',
        'max_semantic_calls':300,'cpu_threads':8,'context_cap':2048,
        'wall_cap_seconds':3600,'worker_memory_cap_bytes':24*1024**3}


@dataclass(frozen=True)
class StructuredEvidence:
    premise: str
    request_sha256: str
    mode: str='structured'
    source_field_coverage: str='ALL_EVENT_DATA_AND_FIVE_CONTEXT_FIELDS_WITH_TYPED_ROLE_NOT_INFERRED_OUTCOME'


def structured_representation(request):
    blocks=[]
    for i,event in enumerate(checked_events(request),1):
        code=event['event_id']; provider=event['provider']
        kind=EVENT_ACTIONS.get(code,'unknown') if provider==SYSMON else ('successful_logon' if code==4624 else 'failed_logon' if code==4625 else 'unknown') if provider==SECURITY else 'unknown'
        role=('Image is the actor process; ImageLoaded, Hashes, Signed, Signature, Company and Product describe the loaded module, not the actor executable.' if provider==SYSMON and code==7 else
              'Image is the local process. Initiated=true means local process initiation; false does not mean initiation by that process. Source/Destination are recorded endpoints, not inferred attack outcomes.' if provider==SYSMON and code==3 else
              'A SetValue record observes a registry write. Details text is a recorded value, not verified service configuration, execution or capability.' if provider==SYSMON and code==13 else
              'Recorded observation only; no inferred malicious intent, effect or causality.')
        payload={**{k:plain(event[k]) for k in ('timestamp_utc','host','provider','channel','event_id') if k in event},'event_data':plain(event['event_data'])}
        blocks.append(f'E{i} records event semantics {kind}. {role}\nExact observed fields: '+json.dumps(payload,ensure_ascii=False,sort_keys=True,allow_nan=False))
    return StructuredEvidence('\n---\n'.join(blocks),request_digest(request))


class DevelopmentNLI(HFVerifier):
    def predict(self,request,rep,*,cap=None):
        if getattr(rep,'mode',None)!='structured': return super().predict(request,rep,cap=cap)
        if not isinstance(rep,StructuredEvidence) or rep!=structured_representation(request):
            raise ValueError('STRUCTURED_REPRESENTATION_BINDING_FAILED')
        import torch
        cap=self.spec.context_cap if cap is None else cap
        if type(cap) is not int or not 8<=cap<=self.spec.context_cap: raise ValueError('UNSUPPORTED_CONTEXT')
        started=time.perf_counter_ns(); claim=request.pair.claim
        total=len(self.tokenizer(rep.premise,claim,truncation=False)['input_ids'])
        diag={'context_cap':cap,'tokens_before':total,'tokens_used':total if total<=cap else 0,
              'model_called':False,'truncated':False,'source_field_coverage':rep.source_field_coverage,
              'hypothesis_tokens':len(self.tokenizer(claim,add_special_tokens=False)['input_ids'])}
        if total>cap:
            return SemanticVerdict('insufficient',None,None,True,True,'JOINT_INPUT_OVER_BUDGET_NO_TRUNCATION',self.spec.model_id,self.spec.revision,time.perf_counter_ns()-started,diag)
        features=self.tokenizer(rep.premise,claim,truncation=False,return_tensors='pt')
        with torch.inference_mode(): probs=self.model(**features).logits[0].softmax(-1).tolist()
        import math
        if len(probs)!=3 or any(not math.isfinite(p) for p in probs): raise ValueError('INVALID_SEMANTIC_SCORES')
        scores={self.mapping[i]:float(p) for i,p in enumerate(probs)}; pred=max(scores,key=scores.get)
        diag['model_called']=True
        return SemanticVerdict(pred,pred,scores[pred],False,True,'PINNED_NLI_ARGMAX_UNCALIBRATED',self.spec.model_id,self.spec.revision,time.perf_counter_ns()-started,diag,scores)


@dataclass(frozen=True)
class BoundSemantic:
    request: object
    evidence: object
    semantic: SemanticVerdict


@dataclass(frozen=True)
class Decision:
    prediction: str
    semantic_abstained: bool
    review_required: bool
    reason: str
    rule: object
    semantic_scores: object
    semantic_prediction: str
    evidence_ids: tuple
    automatic_admissible: bool=False

    @property
    def record(self): return asdict(self)


class DevelopmentCandidate:
    def __init__(self,spec):
        self.spec=spec; self.rules=SemanticRules()

    def evaluate(self,request,bound,*,arm='full'):
        if arm not in {'adapter','rules','full'}: raise ValueError('FIXED_ABLATION_REQUIRED')
        if not isinstance(bound,BoundSemantic) or bound.request is not request:
            raise ValueError('SAME_REQUEST_BINDING_REQUIRED')
        expected=structured_representation(request) if getattr(bound.evidence,'mode',None)=='structured' else representation(request,'compact')
        if expected!=bound.evidence: raise ValueError('EVIDENCE_BINDING_FAILED')
        sem=bound.semantic
        if not isinstance(sem,SemanticVerdict) or (sem.model_id,sem.revision)!=(self.spec.model_id,self.spec.revision):
            raise ValueError('SELECTED_CHECKPOINT_REQUIRED')
        rule=self.rules.evaluate(request,families='adapter_only' if arm=='adapter' else 'full')
        available=sem.token_diagnostics.get('model_called') is True and not sem.abstained and not sem.token_diagnostics.get('truncated')
        pred='insufficient'; reason='SEMANTIC_UNAVAILABLE'; abstain=True
        if rule.applicable:
            pred=rule.prediction; reason='TYPED_SOURCE_PROOF'; abstain=pred=='insufficient'
            # V5-style conflict behavior is held constant in adapter/rules arms.
            if pred=='supported' and available and sem.verdict=='contradicted':
                pred='insufficient'; reason='RULE_NLI_CONFLICT'; abstain=True
            elif arm=='full' and pred=='supported':
                # Full typed proof may override an NLI I; contradiction stays review.
                reason='COMPLETE_TYPED_SOURCE_PROOF_NOT_CONFIDENCE_VOTE'
        elif arm=='full' and rule.extraction.status in {'UNSUPPORTED_QUALIFIER','VALID_PARTIAL'}:
            reason='UNRESOLVED_QUALIFIER_OR_PARTIAL_PARSE'; abstain=True
        elif available:
            pred=sem.verdict; reason='UNPROVEN_SEMANTIC_HYPOTHESIS_REVIEW_ONLY'; abstain=False
            # Never promote opaque citation understanding without a source proof.
            if 'REAL-EV3-' in request.pair.claim:
                pred='insufficient'; reason='OPAQUE_ID_WITHOUT_SOURCE_PROOF'; abstain=True
        return Decision(pred,abstain,True,reason,rule.record,sem.scores,sem.verdict,tuple(request.citation_ids))
