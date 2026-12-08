"""Aggregate existing frozen S2/S3 archives and local source assessments."""
import argparse
import json
from pathlib import Path

import final_claim_review as review
import remediation_actual_v3 as runner


def write_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)


def run(root, output):
    parent = root/'development-experiments-v1'
    rows, pins = [], {}
    for case in sorted(runner.ACCEPTED_FILE_HASHES):
        reused = case in {'S05', 'S08', 'S12'}
        name = (f'remediation-{case}-v3-01' if reused else
                f'remediation-{case}-v3-accelerated-20261202' +
                ('-retry1' if case == 'S01' else ''))
        archive = parent/name
        manifest = runner.check(archive)
        pins[name] = review.sha(archive/'manifest.json')
        result = json.loads((archive/'result.json').read_bytes())
        if manifest['status'] != 'PASS_EXECUTION_DEVELOPMENT_CANDIDATE':
            rows.append(dict(case=case, status=manifest['status'], reused=reused,
                             failure=result.get('failure_reason'), missing_output=True))
            continue
        assert runner._sha(runner.canonical_bytes(result['s2_fork'])) == result['s3']['s2_fork_sha256']
        assessed = parent/f'accelerated-source-review-{case}-20261202'
        summary = review.create(archive, root, assessed)
        data = runner.load_accepted_development_events(root/'reviewed-development-v1',
            root/'development-provisional-v1', case)
        events = [data.resolve(eid, incident_id=data.incident_id, tenant_id=data.tenant_id)
                  for eid in result['retrieved_evidence_ids']]
        s2 = [r for r in result['s2_claims'] if r['action']=='keep']
        s2_assessments = [review.assess(r, events, result['retrieved_evidence_ids']) for r in s2]
        # Assess proposed and retained claims independently of all verifier scores.
        all_assessments = [review.assess(r, events, result['retrieved_evidence_ids'])
                           for r in result['s2_claims']+result['s3']['repair_actions']]
        all_assessment_path = parent/f'accelerated-all-claim-assessments-{case}-20261202.json'
        write_new(all_assessment_path,
            dict(provenance=review.PROVENANCE, archive_manifest_sha256=pins[name],
                 s2=s2_assessments, all_proposed=all_assessments,
                 human_review=None, critical_fact_coverage_judgments=None))
        final = result['s3']['final_claims']
        repairs = result['s3']['repair_actions']
        accepted_repairs = [r for r in repairs if r['result']=='reverified_supported']
        assert final == s2+accepted_repairs
        rows.append(dict(case=case, status=manifest['status'], reused=reused,
            missing_output=False, s1_claims=len(result['s2_claims']), s2_kept=len(s2),
            s2_abstained=sum(r['action']=='abstain' for r in result['s2_claims']),
            s2_removed=sum(r['action']=='remove' for r in result['s2_claims']),
            omission_candidates=result['omission_candidate_count'],
            repair_attempts=len(repairs), repair_accepted=len(accepted_repairs),
            final_claims=len(final),
            final_source_supported=summary['source_supported_count'],
            s2_source_supported=sum(a['assessment']=='source_supported_observed_field' for a in s2_assessments),
            all_proposed_source_supported=sum(a['assessment']=='source_supported_observed_field' for a in all_assessments),
            final_valid_citations=summary['valid_citations_count'],
            introduced_source_inconsistent=sum(a['assessment']!='source_supported_observed_field'
                for a in all_assessments if a['claim_id'] in {r['claim_id'] for r in accepted_repairs}),
            nli_truncated=sum(r['nli_truncated'] for r in result['s2_claims']+repairs),
            s2_retained_in_s3=len(s2),
            s2_fork_sha256=result['s3']['s2_fork_sha256'],
            generation={mode:{k:v for k,v in row.items() if k in
                {'latency_ns','prompt_tokens','output_tokens','done_reason'}}
                for mode,row in result['generation'].items()},
            source_review_manifest_sha256=review.sha(assessed/'manifest.json'),
            all_claim_assessment_sha256=review.sha(all_assessment_path)))
    complete=[r for r in rows if not r['missing_output']]
    totals={k:sum(r[k] for r in complete) for k in (
        's1_claims','s2_kept','s2_abstained','s2_removed','omission_candidates',
        'repair_attempts','repair_accepted','final_claims','final_source_supported',
        's2_source_supported','all_proposed_source_supported','final_valid_citations',
        'introduced_source_inconsistent','nli_truncated','s2_retained_in_s3')}
    result=dict(classification='DEVELOPMENT_EXPLORATORY_NOT_GOLD',
        scenarios_n=10, completed_n=len(complete), missing_n=10-len(complete),
        new_completed_n=sum(not r['reused'] for r in complete), reused_n=3,
        initial_failed_attempt=dict(case='S01',reason='LOCAL_BACKEND_UNAVAILABLE',
            archive='remediation-S01-v3-accelerated-20261202',retained=True),
        source_assessment_provenance=review.PROVENANCE,
        totals=totals, cases=rows,
        cfr=None,ucr=None,csa=None,
        na_reason='No explicit fact-to-summary semantic coverage judgments or complete semantic emitted-claim adjudication. Automated observed-field consistency is reported separately.',
        reference_fact_population=dict(reviewed=20,eligible_high_medium_supported_observable=19,
            provenance='EXISTING_OWNER_REVIEWED_DEVELOPMENT_NOT_GOLD',new_facts=0),
        claim_retention=dict(numerator=totals['s2_retained_in_s3'],denominator=totals['s2_kept']),
        archive_manifest_sha256=pins,
        aggregation_source_sha256=review.sha(Path(__file__)))
    write_new(output,result)
    print(json.dumps({k:v for k,v in result.items() if k not in {'cases','archive_manifest_sha256'}}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    run(args.root,args.output)
