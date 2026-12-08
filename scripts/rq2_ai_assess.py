"""AI exploratory assessment of exact saved D043 forks, never formal gold metrics."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.dataset_d import nanoseconds
from egis_soc.pds01.structured_candidate import FieldProposition
from operational_readiness import private_folder, write_new, file_pins
from operational_component_validation import verify_files
from eval_public_acquire import BASE

BRIDGE = BASE / 'eval-population-bridge-20261204-01'
OUT = BASE / 'ai-RQ2-matched-20261204-01'
ROOT = Path(__file__).resolve().parents[1]
FACT_FIELDS = ('Image', 'ParentImage', 'User', 'TargetUserName', 'SourceIp', 'DestinationIp', 'TargetObject', 'TargetFilename', 'ProcessGuid')


def read(path):
    return json.loads(Path(path).read_bytes())


def fraction(n, d):
    return {'numerator': n, 'denominator': d, 'value': n / d if d else None}


def check_proposition(row, events):
    """Full finite-frame check, not trust in a machine's source_exact flag."""
    p = FieldProposition(row['field'], row['value'], row['host'], row['event_code'],
                         row['time_utc'], tuple(row['citation_ids']))
    if p.text != row['claim_text']:
        return 'insufficient', 'UNVERIFIED_ADDITIONAL_OR_DIFFERENT_CLAIM_TEXT', []
    labels, spans = [], []
    for eid in row['citation_ids']:
        e = events.get(eid)
        if e is None:
            raise ValueError('FOREIGN_OR_MISSING_FIXED_EVIDENCE')
        actual = e['event_data'].get(row['field'])
        bound = e['host'] == row['host'] and e['event_id'] == row['event_code']
        time_matches = p.time_utc is None or nanoseconds(p.time_utc) == nanoseconds(e['timestamp_utc'])
        label = 'insufficient' if not bound or not time_matches or actual is None else ('supported' if str(actual) == row['value'] else 'contradicted')
        labels.append(label)
        spans.append({'evidence_id': eid, 'raw_sha256': e['raw_sha256'], 'host': e['host'], 'event_id': e['event_id'],
            'timestamp_utc': e['timestamp_utc'], 'json_pointer': '/event_data/' + row['field'], 'exact_value': actual})
    label = 'contradicted' if 'contradicted' in labels else ('supported' if all(x == 'supported' for x in labels) else 'insufficient')
    return label, 'AI_ASSISTED_FULL_FINITE_FIELD_PROPOSITION_CHECK_NOT_HUMAN_SEMANTIC_GOLD', spans


def run():
    verify_files(BRIDGE)
    source_path = BRIDGE / 'RQ2-source-only.json'
    sources = read(source_path)['sources']
    out = private_folder(OUT)
    facts = []
    # This stage sees only source-only projection, not reports or operational facts.
    for source in sources:
        for e in source['events']:
            for field in FACT_FIELDS:
                value = e['event_data'].get(field)
                if value is None or value == '[REDACTED]':
                    continue
                facts.append({'fact_id': 'AI-RQ2-' + sha(json_bytes([source['case'], e['evidence_id'], field]))[:20],
                    'case': source['case'], 'evidence_id': e['evidence_id'], 'field': field, 'value': value,
                    'host': e['host'], 'event_id': e['event_id'], 'timestamp_utc': e['timestamp_utc'],
                    'criticality': 'medium' if field in {'Image', 'ParentImage', 'User', 'TargetUserName', 'SourceIp', 'DestinationIp'} else 'low',
                    'criticality_uncertain': True, 'observable': True,
                    'exact_evidence_span': {'json_pointer': '/event_data/' + field, 'exact_value': value, 'raw_sha256': e['raw_sha256']},
                    'annotation_source': 'AI_ASSISTED', 'human_reviewed': False, 'independent_gold': False})
    write_new(out / 'source-first-facts.json', {'facts': facts, 'source_only_sha256': sha(source_path.read_bytes()),
        'operational_inventory_or_old19facts_used': False, 'generated_reports_seen_during_fact_projection': False,
        'criticality': 'AI_PROVISIONAL_NOT_HUMAN_ADJUDICATED', 'machine_generated_utc': datetime.now(timezone.utc).isoformat()})
    write_new(out / 'source-first-seal.json', {'facts_sha256': sha((out / 'source-first-facts.json').read_bytes()),
        'fact_count': len(facts), 'sealed_before_report_annotation': True})
    annotations = []
    repairs = []
    metrics_by_case = {}
    all_stage = {'S2': [], 'S3': []}
    all_coverage = {'S2': [], 'S3': []}
    introduced = []
    for source in sources:
        result_path = BASE / source['archive'] / 'result.json'
        original = read(result_path)
        manifest = read(BASE / source['archive'] / 'manifest.json')
        if sha(result_path.read_bytes()) != manifest['file_sha256']['result.json']:
            raise ValueError('SAVED_RQ2_OUTPUT_DRIFT')
        from remediation_actual_v3 import canonical_bytes
        if sha(canonical_bytes(original['s2_fork'])) != original['s3']['s2_fork_sha256']:
            raise ValueError('MATCHED_S2_FORK_HASH_MISMATCH')
        if original['retrieved_evidence_ids'] != source['retrieved_evidence_ids']:
            raise ValueError('SOURCE_FIRST_FACT_AND_REPORT_SCOPE_MISMATCH')
        events = {e['evidence_id']: e for e in source['events']}
        kept = set(original['s2_fork']['s2_kept_claim_ids'])
        s2 = [r for r in original['s2_claims'] if r['claim_id'] in kept]
        s3 = original['s3']['final_claims']
        stage_rows = {}
        for stage, rows in [('S2', s2), ('S3', s3)]:
            records = []
            for raw in rows:
                # Label-free projection: never read model scores/verdicts to annotate.
                row = {k: raw[k] for k in ('claim_id', 'claim_text', 'field', 'value', 'host', 'event_code', 'time_utc', 'citation_ids')}
                label, reason, spans = check_proposition(row, events)
                record = dict(row, case=source['case'], stage=stage, reference_label=label,
                    annotation_source='AI_ASSISTED', human_reviewed=False, independent_gold=False,
                    citation_full_support=label == 'supported', reason=reason, exact_evidence_spans=spans,
                    atomicity='FINITE_SINGLE_FIELD_PREDICATE_NOT_FREE_PROSE_CERTIFICATION')
                annotations.append(record); records.append(record); all_stage[stage].append(record)
            stage_rows[stage] = records
        coverage_by_stage = {}
        local_facts = [f for f in facts if f['case'] == source['case'] and f['criticality'] == 'medium']
        for stage, records in stage_rows.items():
            coverage = []
            for fact in local_facts:
                matches = [r['claim_id'] for r in records if r['reference_label'] == 'supported' and r['field'] == fact['field']
                    and r['value'] == str(fact['value']) and r['host'] == fact['host'] and r['event_code'] == fact['event_id']
                    and fact['evidence_id'] in r['citation_ids']]
                cov = {'case': source['case'], 'fact_id': fact['fact_id'], 'stage': stage, 'fully_covered_AI': bool(matches),
                    'covering_claim_ids': matches, 'annotation_source': 'AI_ASSISTED', 'criticality_uncertain': True}
                all_coverage[stage].append(cov); coverage.append(cov)
            coverage_by_stage[stage] = coverage
        # Predecessor-existence; finite exact predicates only, no loose keyword match.
        def signature(r):
            return json_bytes({k:r[k] for k in ('claim_text','field','value','host','event_code','time_utc','citation_ids')})
        old_unsupported = {signature(r) for r in stage_rows['S2'] if r['reference_label'] != 'supported'}
        introduced.extend({'case': source['case'], 'claim_id': r['claim_id']} for r in stage_rows['S3']
            if r['reference_label'] != 'supported' and signature(r) not in old_unsupported)
        old_ids = {r['claim_id'] for r in stage_rows['S2']}
        repairs.extend(dict(case=source['case'], claim_id=r['claim_id'], AI_supported=r['reference_label']=='supported',
                            source_archive=source['archive']) for r in stage_rows['S3'] if r['claim_id'] not in old_ids)
        metrics_by_case[source['case']] = {'s2_fork_sha256': original['s3']['s2_fork_sha256'],
            'archive_manifest_sha256': source['archive_manifest_sha256'], 'S2_claims':len(s2),'S3_claims':len(s3),
            'AI_medium_fact_denominator':len(local_facts), 'S2_AI_covered':sum(r['fully_covered_AI'] for r in coverage_by_stage['S2']),
            'S3_AI_covered':sum(r['fully_covered_AI'] for r in coverage_by_stage['S3'])}
    stages = {}
    for stage, rows in all_stage.items():
        cov = all_coverage[stage]
        cfr = fraction(sum(r['fully_covered_AI'] for r in cov),len(cov))
        stages[stage] = {'AI_CFR_proxy':cfr,'AI_omission_proxy':fraction(len(cov)-sum(r['fully_covered_AI'] for r in cov),len(cov)),
            'AI_UCR_proxy':fraction(sum(r['reference_label']!='supported' for r in rows),len(rows)),
            'AI_CSA_proxy':fraction(sum(r['citation_full_support'] for r in rows),len(rows)),
            'labels':dict(Counter(r['reference_label'] for r in rows))}
    write_new(out / 'annotations-and-coverage.json', {'claim_annotations':annotations,'coverage':all_coverage,
        'repairs':repairs,'introduced_unsupported':introduced,'source_first_fact_sha256':sha((out/'source-first-facts.json').read_bytes()),
        'actual_human_judgments':0,'original_D043_review_packet_modified':False})
    write_new(out / 'AI-exploratory-RQ2-metrics.json', {'scope':'EXACT_HISTORICAL_D043_MATCHED_FORKS_AI_SOURCE_PROJECTION_ONLY',
        'stages':stages,'by_case':metrics_by_case,'AI_introduced_unsupported':len(introduced),
        'AI_repair_source_support':fraction(sum(r['AI_supported'] for r in repairs),len(repairs)),
        'AI_repair_added_fact_coverage':sum(r['fully_covered_AI'] for r in all_coverage['S3'])-sum(r['fully_covered_AI'] for r in all_coverage['S2']),
        'formal_metrics':{'CFR':None,'UCR':None,'CSA':None,'omission_rate':None,'introduced_unsupported':None,'repair_effectiveness':None},
        'formal_reason':'NO_SUITABLE_INDEPENDENT_HUMAN_CRITICAL_FACT_SUPPORT_COVERAGE_OR_PREDECESSOR_REFERENCES',
        'limits':['PROVISIONAL_AI_CRITICALITY','FINITE_FIELD_RULE_SEMANTICS_CIRCULARITY','ONE_EXPOSED_PDS_LINEAGE',
                  'NO_GENERAL_LANGUAGE_COVERAGE_OR_PARAPHRASE_ADJUDICATION','NOT_OPERATIONAL48_POPULATION','NO_HISTORICAL_REGENERATION'],
        'actual_human_judgments':0,'new_model_calls':0})
    write_new(out / 'manifest.json', {'files_sha256':file_pins(out),'source_sha256':sha(Path(__file__).read_bytes())})
    print(json.dumps({'matched_cases':len(sources),'source_first_AI_facts':len(facts),'stages':stages,
        'AI_supported_repairs':sum(r['AI_supported'] for r in repairs),'AI_repair_count':len(repairs),
        'formal_metrics':None,'new_model_calls':0}),flush=True)


if __name__ == '__main__':
    run()
