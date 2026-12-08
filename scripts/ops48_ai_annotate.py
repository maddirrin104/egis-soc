"""Case-by-case AI annotation, NOT verifier code, human labels or formal acceptance."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

from egis_soc.dataset_v2 import sha, json_bytes
from operational_readiness import write_new, file_pins
from operational_component_validation import verify_files
from ai_exploratory_references import OPS, OUT

SUPPORTED = {'S01': [1,2,3,4,5,6], 'S02': [1,3,4,5,6], 'S03': [1,2,3,4,6],
             'S05': [1,2,3,4,5,6], 'S06': [1,2], 'S07': [1,2,3], 'S08': [1,2,3],
             'S10': [4], 'S11': [1,2,3], 'S12': [3,4,5,6]}
FIELDS = {
 'S01': {1:['Image','EventType','TargetObject','UtcTime'],2:['Image','EventType','TargetObject','UtcTime'],3:['Image','EventType','TargetObject','UtcTime'],4:['host'],5:['provider'],6:['event_id']},
 'S02': {1:['host','ProcessId','ImageLoaded'],2:['host','ProcessId','Protocol','DestinationIp','DestinationPort','Initiated'],3:['host','ProcessId','Protocol','DestinationIp','DestinationPort','Initiated'],4:['Hashes'],5:['SourceIp'],6:['DestinationPortName']},
 'S03': {1:['Image','CommandLine'],2:['Image','ParentImage','ParentCommandLine'],3:['Image','EventType','TargetObject'],4:['Image','ImageLoaded'],5:['Image','ImageLoaded','Hashes','Signed','Signature','Company'],6:['host']},
 'S05': {1:['Image','Protocol','DestinationPort','DestinationHostname','Initiated'],2:['Image','User'],3:['Image','CommandLine'],4:['Image','CommandLine'],5:['Image','User'],6:['ParentProcessId','Product']},
 'S06': {1:['Image','User'],2:['Image','ProcessId','EventType','TargetObject','Details'],3:['Image','ProcessId','Protocol','DestinationIp','DestinationPort','Initiated']},
 'S07': {i:['Image','ProcessId','EventType','TargetObject'] for i in [1,2,3]},
 'S08': {i:['Image','ProcessId','EventType','TargetObject'] for i in [1,2,3]},
 'S10': {1:['TargetObject','Details','EventType','Image'],2:['TargetObject','Details','EventType','Image'],3:['TargetObject','Details','EventType','Image'],4:['Image','ProcessId'],5:['TargetObject','Details'],6:['TargetObject','Details']},
 'S11': {1:['Image','ProcessId','EventType','TargetObject'],2:['Image','ProcessId','EventType','TargetObject'],3:['Image','ProcessId','Protocol','DestinationIp','DestinationPort','DestinationPortName','Initiated']},
 'S12': {1:['SourceIp','DestinationIp','DestinationPort','DestinationPortName','Initiated'],2:['SourceHostname','DestinationHostname','host'],3:['Image','User'],4:['Image'],5:['Image','ParentImage','ParentCommandLine'],6:['Image']}}


def run():
    verify_files(OPS)
    seal = json.loads((OUT / 'source-first-seal.json').read_bytes())
    if sha((OUT / 'source-first-facts.json').read_bytes()) != seal['facts_sha256'] or seal['claim_file_loaded_by_this_stage']:
        raise ValueError('SOURCE_FIRST_SEAL_REQUIRED_BEFORE_CLAIM_ANNOTATION')
    # No candidate outputs are loaded anywhere in this annotation stage.
    original = json.loads((OPS / '02-blind-claims.json').read_bytes())
    support_ids = {f'OPS-FRESH-{group}-{i:02}' for group, indices in SUPPORTED.items() for i in indices}
    contradicted_ids = {'OPS-FRESH-S02-02', 'OPS-FRESH-S06-03'}
    insufficient_ids = {'OPS-FRESH-S03-05', 'OPS-FRESH-S10-01', 'OPS-FRESH-S10-02', 'OPS-FRESH-S10-03',
                        'OPS-FRESH-S10-05', 'OPS-FRESH-S10-06', 'OPS-FRESH-S12-01', 'OPS-FRESH-S12-02'}
    if {r['pair_id'] for r in original} != support_ids | contradicted_ids | insufficient_ids:
        raise ValueError('ANNOTATED_ORIGINAL_POPULATION_MUST_MATCH_EXACTLY_NO_DEFAULT_LABEL')
    rows = []
    for r in original:
        pid = r['pair_id']; group = pid.split('-')[2]; number = int(pid.split('-')[3])
        label = 'supported' if pid in support_ids else ('contradicted' if pid in contradicted_ids else 'insufficient')
        fields = FIELDS[group][number]
        spans = []
        for e in r['evidence']:
            top = {k:e[k] for k in ('host','provider','channel','event_id','timestamp_utc')}
            spans.append({'evidence_id':e['evidence_id'],'raw_sha256':e['raw_sha256'],'context':top,
                'exact_fields':{f:e['event_data'][f] for f in fields if f in e['event_data']},
                'exact_top_level_fields':{f:e[f] for f in fields if f in e}})
        reason = 'AI source-backed observation: cited record field values/event identity support this proposition at recorded-log specificity; no security outcome is inferred.'
        ambiguities = []
        if pid in contradicted_ids:
            reason = 'Claim attributes initiation to the explicitly bound local process, but exact data.Initiated="false" refutes local initiation. Endpoint/protocol agreement does not override that counter-evidence.'
        if pid == 'OPS-FRESH-S03-05':
            reason = 'Sysmon7 Hashes/Signed/Signature describe the loaded module psapi.dll, not the hosting D:\\Onedrive_fotos.exe binary. No hosting-process hash or signature is supplied; both attributes are Insufficient, not direct contradiction.'
            ambiguities.append('LOADED_MODULE_VERSUS_HOST_PROCESS_ATTRIBUTE_BINDING')
        if group == 'S10' and number in (1,2,3):
            reason = 'Exact TargetObject is a per-user MuiCache entry and Details a cached resource/description; SetValue here does not establish operational configuration of the named service. The stronger service-configuration effect is not supported or explicitly negated.'
            ambiguities.append('REGISTRY_CACHE_WRITE_VERSUS_SERVICE_CONFIGURATION')
        if group == 'S10' and number in (5,6):
            reason = 'Details contains a cached textual description. It supports reporting what that text says, but does not independently verify the unqualified real-world service capability asserted by this claim.'
            ambiguities.append('RECORDED_DESCRIPTION_VERSUS_TRUE_SERVICE_CAPABILITY')
        if pid == 'OPS-FRESH-S10-04':
            reason = 'All three exact records have Image=services.exe and ProcessId=616. Supported only as the actor identity of these registry writes; this does not inherit a claim that services were operationally reconfigured.'
            ambiguities.append('CONFIGURATION_WORD_INTERPRETED_AS_RECORDED_REGISTRY_WRITE_ONLY_ALTERNATE_I_REQUIRES_HUMAN')
        if pid == 'OPS-FRESH-S12-01':
            reason = 'Source/destination tuple and time are recorded, but Initiated=false refers to local initiation. An unqualified assertion of who initiated the remote connection is not fully established. AI conservatively I; S under a tuple-only reading is a genuine unresolved alternative.'
            ambiguities.append('GENERIC_REMOTE_INITIATION_VERSUS_LOCAL_INITIATED_FLAG_ALTERNATE_SUPPORTED')
        if pid == 'OPS-FRESH-S12-02':
            reason = 'SourceHostname is "-"; the claimed source FQDN occurs as DestinationHostname, not an established source hostname. Do not infer source identity by swapping source/destination fields. Insufficient rather than claiming an unknown source is explicitly refuted.'
            ambiguities.append('UNKNOWN_SOURCE_HOSTNAME_FIELD_ROLE_INVERSION')
        if group == 'S01' and number in (1,2,3):
            reason += ' Claim UTC is grounded in exact data.UtcTime; system-record timestamp differs and is not silently equated.'
            ambiguities.append('REPORTED_UTC_FIELD_DIFFERS_FROM_SYSTEM_RECORD_TIMESTAMP')
        if pid == 'OPS-FRESH-S02-04':
            reason = 'The MD5 value is present in Hashes of the Sysmon7 loaded image; the claim refers to that loaded image, unlike attributing it to the hosting executable.'
        split = pid in {'OPS-FRESH-S03-05', 'OPS-FRESH-S05-06'}
        atoms = ([{'predicate':'HOST_PROCESS_HASH','label':'insufficient'}, {'predicate':'HOST_PROCESS_SIGNATURE','label':'insufficient'}]
                 if pid == 'OPS-FRESH-S03-05' else ([{'predicate':'PARENT_PROCESS_ID','label':'supported'}, {'predicate':'PRODUCT','label':'supported'}]
                 if pid == 'OPS-FRESH-S05-06' else [{'predicate':'ORIGINAL_BOUND_PROPOSITION','label':label}]))
        rows.append({'pair_id':pid,'claim_sha256':sha(r['text'].encode()),'evidence_ids':r['citation_ids'],
            'reference_label':label,'annotation_source':'AI_ASSISTED','human_reviewed':False,'independent_gold':False,
            'reason':reason,'exact_evidence_spans':spans,'citation_support':'full' if label=='supported' else ('not_supported' if label=='contradicted' or pid=='OPS-FRESH-S03-05' else 'partial'),
            'atomicity':'requires_split' if split else 'atomic_or_single_quantified_relation',
            'annotated_atoms':atoms,'criticality':'low' if group in {'S01','S07','S08','S10'} else 'medium',
            'criticality_uncertain':True,'ambiguity_flags':ambiguities,
            'supported_field_assertions':fields if label=='supported' else []})
    coverage = []
    for fact in json.loads((OUT / 'source-first-facts.json').read_bytes())['facts']:
        matching = [r['pair_id'] for r in rows if r['reference_label']=='supported' and fact['evidence_ids'][0] in r['evidence_ids'] and fact['field'] in r['supported_field_assertions']]
        coverage.append({'fact_id':fact['fact_id'],'status':'fully_covered_under_AI_field_predicate' if matching else 'not_covered',
            'claim_ids':matching,'criticality':fact['criticality'],'criticality_uncertain':True,
            'annotation_source':'AI_ASSISTED','scope':'SINGLE_ORIGINAL_DRAFT48_NOT_S2_S3_OR_FORMAL_CFR'})
    write_new(OUT / 'references.json', {'rows':rows,'annotation_source':'AI_ASSISTED','actual_human_judgments':0,
        'original_packet_manifest_sha256':sha((OPS / 'manifest.json').read_bytes()),'source_first_facts_sha256':seal['facts_sha256'],
        'candidate_predictions_visible_during_annotation':False,'owner_authorization_is_not_human_label_review':True,
        'machine_annotated_utc':datetime.now(timezone.utc).isoformat(),
        'parent_unit_policy':'KEEP_ALL48_ORIGINAL_HYPOTHESES_LABEL_COMPOSITION;NONATOMIC_DIAGNOSTIC_NOT_PRIMARY_ATOMIC_GOLD',
        'time_policy':'SOURCE_RECORDED_SYSTEM_OR_EXPLICIT_UTC_FIELD_NOT_PHYSICAL_CAUSAL_TIME',
        'circularity_limit':'SOURCE_FIELD_ASSERTION_CHECKS_OVERLAP_RULE_SEMANTICS;NOT_INDEPENDENT_RULE_SUPERIORITY',
        'disagreement_limit':'AI_SEMANTIC_ALTERNATIVES_RECORDED_NOT_INDEPENDENT_RATER_AGREEMENT'})
    write_new(OUT / 'draft-fact-coverage.json', {'rows':coverage,'formal_CFR':None,'formal_UCR':None,'formal_CSA':None,
        'S2_S3_comparison':False,'repair_correctness':None,'reason':'ORIGINAL48_IS_A_DRAFT_NOT_MATCHED_REPAIR_FORK'})
    write_new(OUT / 'reference-seal.json', {'references_sha256':sha((OUT / 'references.json').read_bytes()),
        'all48_original_ids_retained':True,'sealed_before_any_candidate_inference':True,
        'labels':dict(Counter(r['reference_label'] for r in rows)), 'requires_split':sum(r['atomicity']=='requires_split' for r in rows),
        'human_judgments':0})
    write_new(OUT / 'manifest.json', {'files_sha256':file_pins(OUT),'source_sha256':sha(Path(__file__).read_bytes())})
    print(json.dumps({'AI_reference_count':len(rows),'labels':dict(Counter(r['reference_label'] for r in rows)),
        'non_atomic_parents':2,'formal_human_metrics':None,'candidate_predictions_read':False}), flush=True)


if __name__ == '__main__':
    run()
