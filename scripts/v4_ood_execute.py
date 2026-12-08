"""Gated canonical-incident A/B inference -> sealed predictions -> scoring.

Never acquires/unseals a source or authenticates a human. External custody,
independently retained approvals and a reviewed canonical adapter are required.
No real population/gate bundle is supplied by this repository.
"""
import argparse
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from egis_soc.development.contract import VerifierInput, OrderedEvidence, _snapshot, _FORBIDDEN_FIELDS, run_v2
from egis_soc.development_data import DevelopmentData
from egis_soc.development_retrieval import _passage
from egis_soc.development_v2 import DevelopmentV2, NLIPair, MODEL_ID, MODEL_REVISION, NLI_LABELS, LABEL_MAP, _probabilities
from egis_soc.pds01.evidence_nli_compact_v1 import serialize, score_serialization
from egis_soc.pds01.hybrid_compact_v1 import CompactHybrid
from egis_soc.pds01.applicability_hybrid_v1 import ApplicabilityHybrid
from egis_soc.pds01.remediation_candidate_v3 import Verifier, RemediatedFieldRules
from nca_benchmark_v1 import write, metrics, attempt

GATES=('source_admission','rights_privacy','run_lineage_independence',
       'exact_near_duplicate_audit','incident_tenant_boundaries','annotation_adjudication',
       'unused_A_test','B_reservation','split_lock','method_adapter_lock',
       'calibration_lock','custodian_execution_release')
ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_pinned(path,expected):
    path=Path(path)
    if not path.is_absolute() or any(p.is_symlink() or p.is_junction() for p in (path,*path.parents)):
        raise ValueError('absolute_unlinked_record_required')
    if sha(path)!=expected:raise ValueError('pinned_record_drift')
    return json.loads(path.read_bytes())


def check_authority(path,expected):
    packet=read_pinned(path,expected)
    if packet['route'] not in {'CONFIRMATORY_RQ3','APPROVED_EXPLORATORY_E_OOD_01'}:
        raise PermissionError('no_approved_route')
    required=GATES if packet['route']=='CONFIRMATORY_RQ3' else tuple(g for g in GATES if g not in {'unused_A_test','annotation_adjudication'})+('exploratory_amendment','owner_source_reference_review')
    for name in required:
        ref=packet['gates'].get(name)
        if not ref:raise PermissionError('missing_gate_'+name)
        record=read_pinned(ref['path'],ref['sha256'])
        if (record.get('gate')!=name or record.get('route')!=packet['route']
                or record.get('status')!='APPROVED' or not record.get('approver')
                or not record.get('actual_utc') or record.get('method_sha256')!=packet['method_sha256']
                or record.get('population_sha256')!=packet['population_sha256']):
            raise PermissionError('unresolved_gate_'+name)
        stamp=datetime.fromisoformat(record['actual_utc'].replace('Z','+00:00'))
        if stamp.utcoffset() is None:raise ValueError('approval_time_timezone_required')
    # The method lock must enumerate the executed code closure, including this
    # adapter and candidate sources. Matching hashes do NOT authenticate approval.
    method=read_pinned(packet['method_path'],packet['method_sha256'])
    required_sources={'scripts/v4_ood_execute.py','src/egis_soc/pds01/evidence_nli_compact_v1.py',
                      'src/egis_soc/pds01/hybrid_compact_v1.py'}
    required_sources.update(json.loads((ROOT/'configs/engineering-release-2026-12-02.json').read_bytes())['file_sha256'])
    required_sources.update(json.loads((ROOT/'experiments/nca_v1_20261202_01/lock.json').read_bytes())['source_sha256'])
    required_sources.add('src/egis_soc/pds01/applicability_hybrid_v1.py')
    if not required_sources<=set(method['source_sha256']):raise PermissionError('adapter_not_method_locked')
    for name,digest in method['source_sha256'].items():
        source=ROOT/name
        if not source.resolve().is_relative_to(ROOT) or sha(source)!=digest:raise ValueError('method_source_drift')
    return packet


def restricted_acl(parent):
    if os.name!='nt':raise PermissionError('reviewed_Windows_custody_checker_required')
    script=r'''
$ErrorActionPreference='Stop'
$acl=Get-Acl -LiteralPath $env:EGIS_OOD_EXECUTION_ROOT
if (-not $acl.AreAccessRulesProtected) { throw 'Unprotected execution directory' }
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowed=@($sid,'S-1-5-18','S-1-5-32-544')
foreach ($rule in $acl.Access) {
  $principal=$rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
  if ($rule.AccessControlType -eq 'Allow' -and $principal -notin $allowed) { throw 'Broad execution ACL' }
}
'''
    subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],
                   env={**os.environ,'EGIS_OOD_EXECUTION_ROOT':str(parent)},check=True,capture_output=True)


@dataclass(frozen=True)
class CanonicalEvaluationRequest(VerifierInput):
    """Explicit approved canonical profile; NEVER relabel real logs synthetic.

    Construction is trusted code, called only after external gate validation.
    Existing legacy outputs are internal contracts; dataset source/partition and
    evaluation provenance are preserved by the runner, not inferred from tags.
    """
    def __post_init__(self):
        d,p=self.data,self.pair
        if (d.partition!='authorized_evaluation' or not d.manifest_sha256
                or not d.source_dataset or d.source_dataset=='synthetic'
                or p.incident_id!=d.incident_id or p.tenant_id!=d.tenant_id
                or not p.claim.strip() or p.claim!=p.claim.strip() or p.gold_status!='NOT_GOLD'
                or not p.evidence_ids or len(set(p.evidence_ids))!=len(p.evidence_ids)
                or self.citation_ids!=p.evidence_ids):
            raise ValueError('canonical_evaluation_scope_contract')
        # NOT_GOLD is the NLI input's no-label marker, not reference provenance.
        object.__setattr__(self,'data',DevelopmentData(d.incident_id,d.tenant_id,d.partition,
            d.lineage_group,d.source_dataset,d.manifest_sha256,tuple(_snapshot(e) for e in d.events)))
        if len({e['evidence_id'] for e in d.events})!=len(d.events):raise ValueError('duplicate_event_id')
        for e in self.data.events:
            if (e['incident_id']!=d.incident_id or e['tenant_id']!=d.tenant_id
                    or not e.get('source_ref') or not e.get('raw_sha256')
                    or len(e['raw_sha256'])!=64 or not e.get('timestamp_utc')
                    or not isinstance(e['event_data'],Mapping)):
                raise ValueError('canonical_provenance_contract')
            for fields in (e,e['event_data']):
                if any(k.casefold() in _FORBIDDEN_FIELDS or 'gold' in k.casefold()
                       or k.casefold().startswith('human_') for k in fields):
                    raise ValueError('reference_leakage')
        expected=tuple(OrderedEvidence(eid,_passage(self.data.resolve(eid,
            incident_id=p.incident_id,tenant_id=p.tenant_id)),p.incident_id,p.tenant_id) for eid in p.evidence_ids)
        if self.evidence!=expected:raise ValueError('canonical_evidence_order_or_value_drift')


class CanonicalNLI(DevelopmentV2):
    def predict(self,data,pair):
        premise='\n---\n'.join(_passage(data.resolve(eid,incident_id=pair.incident_id,
                            tenant_id=pair.tenant_id)) for eid in pair.evidence_ids)
        logits,truncated=self.backend.score(premise,pair.claim)
        return {'prediction':LABEL_MAP[NLI_LABELS[max(range(3),key=lambda i:logits[i])]],
                'scores':_probabilities(logits),'reason':'PINNED_NLI_ARGMAX',
                'model_id':MODEL_ID,'model_revision':MODEL_REVISION,'truncated':truncated}


def predict_cohort(cohort,backend,population_sha):
    """Label-free, scoped inference over exact canonical cited evidence."""
    if any('label' in c or 'reference' in c for c in cohort['claims']):raise ValueError('labels_in_model_input')
    events=cohort['events'];indexed={e['evidence_id']:e for e in events}
    if len(indexed)!=len(events):raise ValueError('duplicate_event_id')
    seen=set();rows=[]
    for c in cohort['claims']:
        if c['pair_id'] in seen:raise ValueError('duplicate_pair_id')
        seen.add(c['pair_id']);ids=tuple(c['evidence_ids'])
        selected=tuple(indexed[eid] for eid in ids)
        data=DevelopmentData(c['incident_id'],c['tenant_id'],'authorized_evaluation',
            c['component'],cohort['collection'],population_sha,selected)
        pair=NLIPair(c['pair_id'],c['incident_id'],c['tenant_id'],c['claim'],ids)
        evidence=tuple(OrderedEvidence(e['evidence_id'],_passage(e),e['incident_id'],e['tenant_id']) for e in selected)
        request=CanonicalEvaluationRequest(data,pair,evidence,ids)
        t=time.perf_counter_ns();v2,v3=Verifier(CanonicalNLI(backend),rules=RemediatedFieldRules({})).compare(request)
        elapsed=time.perf_counter_ns()-t
        arms={'V2':attempt(v2,elapsed),'V3':attempt(v3,elapsed)}
        t=time.perf_counter_ns();aah=ApplicabilityHybrid().evaluate(request,v2)
        arms['V4-AAH']={'prediction':aah.prediction,'review_required':aah.review_required,
                        'latency_ns':elapsed+time.perf_counter_ns()-t,'rule_applicable':aah.rule_state.startswith('APPLICABLE_')}
        t=time.perf_counter_ns();serialized=serialize(request,backend.tokenizer,'multi_evidence')
        logits=score_serialization(request,serialized,backend)
        out=CompactHybrid().evaluate(request,serialized,logits)
        arms['V4-Compact']={'prediction':out.semantic_prediction,'review_required':out.analyst_review_required,
             'latency_ns':time.perf_counter_ns()-t,'rule_applicable':out.rule_state.startswith('APPLICABLE_'),
             'abstained':out.abstained,'fallback_used':out.fallback_used}
        rows.append({'pair_id':c['pair_id'],'arms':arms})
    if not rows:raise ValueError('empty_population')
    return rows


def execute(packet,output):
    # All authority is validated BEFORE opening population/evidence/references.
    population=read_pinned(packet['population_path'],packet['population_sha256'])
    if set(population['environments'])!={'A','B'}:raise ValueError('matched_A_B_required')
    metadata=population['environments'];a,b=metadata['A'],metadata['B']
    if a['collection']==b['collection'] or set(a['components'])&set(b['components']):raise ValueError('declared_lineage_overlap')
    if a['construction_sha256']!=b['construction_sha256']:raise ValueError('incomparable_populations')
    # Output must already be an approved restricted parent outside the repo.
    parent=Path(packet['execution_root']).resolve()
    if (not parent.is_absolute() or parent.is_relative_to(ROOT) or output.exists()
            or output.parent.resolve()!=parent or not parent.is_dir()
            or any(p.is_symlink() or p.is_junction() for p in (output,*output.parents))):
        raise ValueError('restricted_create_only_execution_destination_required')
    restricted_acl(parent)
    output.mkdir()
    import pds01_development_experiment as baseline
    baseline._preflight_model_cache()
    model_pins=json.loads((ROOT/'experiments/w4_matched_synthetic_v1/manifest.json').read_bytes())['model_cache_file_sha256']
    snapshot=Path(os.environ['HF_HUB_CACHE'])/'models--cross-encoder--nli-distilroberta-base'/'snapshots'/MODEL_REVISION
    if any(sha(snapshot/n)!=h for n,h in model_pins.items()):raise ValueError('model_tokenizer_drift')
    from egis_soc.w8_actual import LocalOnlyNLIBackend
    backend=LocalOnlyNLIBackend();predictions={}
    for env,meta in metadata.items():
        cohort=read_pinned(meta['inputs_path'],meta['inputs_sha256'])
        if cohort['collection']!=meta['collection']:raise ValueError('collection_mismatch')
        if set(c['component'] for c in cohort['claims'])!=set(meta['components']):raise ValueError('component_membership_mismatch')
        predictions[env]=predict_cohort(cohort,backend,packet['population_sha256'])
        write(output/(env+'-predictions.json'),predictions[env])
    write(output/'prediction-seal.json',{'files_sha256':{env:sha(output/(env+'-predictions.json')) for env in predictions},
                                        'method_sha256':packet['method_sha256']})
    # No labels have been read before the prediction seal above.
    results={}
    for env,meta in metadata.items():
        references=read_pinned(meta['references_path'],meta['references_sha256'])
        expected='INDEPENDENT_HUMAN' if packet['route']=='CONFIRMATORY_RQ3' else 'OWNER_REVIEWED_EXPLORATORY'
        if references['provenance']!=expected:raise ValueError('reference_provenance_gate')
        labels=references['labels']
        if set(labels)!={r['pair_id'] for r in predictions[env]}:raise ValueError('reference_denominator_mismatch')
        if any(v not in {'supported','contradicted','insufficient'} for v in labels.values()):raise ValueError('invalid_reference')
        scored=[dict(row,label=labels[row['pair_id']]) for row in predictions[env]]
        results[env]=metrics(scored,tuple(scored[0]['arms']))
    write(output/'results.json',{'route':packet['route'],'environments':results,
          'warning':'Software validates pinned declarations, not reviewer identity, independence, legal rights or ACL authenticity.'})
    write(output/'manifest.json',{'files_sha256':{p.name:sha(p) for p in output.iterdir()}})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--authority',type=Path,required=True);p.add_argument('--authority-sha256',required=True)
    p.add_argument('--output',type=Path);p.add_argument('--execute',action='store_true')
    a=p.parse_args();packet=check_authority(a.authority,a.authority_sha256)
    if a.execute:
        if a.output is None:p.error('--execute requires --output')
        execute(packet,a.output)
    else:print('GATE_RECORDS_PINNED; payloads unopened; external authenticity/custody still required')
