"""Local source-grounded field assessment + read-only W8 review view; NOT human gold."""
import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path

import remediation_actual_v3 as runner

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = 'AI_AUTHORED_LOCAL_DETERMINISTIC_SOURCE_ASSESSMENT_NOT_INDEPENDENT_GOLD'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError('timezone_required')
    return parsed.astimezone(timezone.utc)


def assess(row, events, retrieved_ids):
    """No verifier predictions, scores, rule traces or generator gold are read here."""
    ids = row['citation_ids']
    cited = [e for e in events if e['evidence_id'] in ids]
    citation_valid = (bool(ids) and len(set(ids)) == len(ids)
                      and len(cited) == len(ids) and set(ids) <= set(retrieved_ids))
    expected_text = (f"Event {row['event_code']} on host {row['host']} recorded "
                     f"{row['field']} as {row['value']}")
    if row['time_utc'] is not None:
        expected_text += f" at {row['time_utc']}"
    text_exact = row['claim_text'] == expected_text + '.'
    checks = []
    for event in cited:
        field_value = event['event_data'].get(row['field'])
        checks.append(dict(evidence_id=event['evidence_id'],
            entity_match=event['host'] == row['host'],
            event_match=event['event_id'] == row['event_code'],
            timestamp_match=(row['time_utc'] is None or utc(row['time_utc']) == utc(event['timestamp_utc'])),
            explicit_field_match=(type(field_value) in (str, int) and str(field_value) == row['value']),
            immutable_locator_present=bool(event.get('source_ref'))))
    support = citation_valid and text_exact and any(all(v for k, v in c.items()
        if k != 'evidence_id') for c in checks)
    return dict(claim_id=row['claim_id'], citation_valid=citation_valid,
        exact_observed_field_text=text_exact, checks=checks,
        timestamp_asserted=row['time_utc'] is not None,
        outcome_asserted=row['field'] in {'Outcome', 'Status'},
        assessment='source_supported_observed_field' if support else 'OWNER_REVIEW_REQUIRED',
        unsupported_inference_detected=not text_exact,
        independent_human_review=False,
        owner_review='Confirm source interpretation, relevance and completeness; no attack outcome is implied.')


def render(result, assessments, events):
    esc = lambda value: html.escape(str(value), quote=True)
    sections = []
    by_id = {a['claim_id']: a for a in assessments}
    for row in result['s3']['final_claims']:
        a = by_id[row['claim_id']]
        citations = []
        for eid in row['citation_ids']:
            event = next(e for e in events if e['evidence_id'] == eid)
            # Field-relevant source excerpt; full original record stays in custody.
            excerpt = {k: event[k] for k in ('evidence_id', 'source_ref', 'host', 'event_id', 'timestamp_utc')}
            excerpt['event_data'] = {row['field']: event['event_data'].get(row['field'])}
            citations.append('<details><summary>Evidence ' + esc(eid) + '</summary><pre>'
                             + esc(json.dumps(excerpt, indent=2, ensure_ascii=False)) + '</pre></details>')
        sections.append('<article><h2>' + esc(row['claim_id']) + '</h2><p>' + esc(row['claim_text'])
            + '</p><p>Verifier: ' + esc(row['v3']) + '; review flag: ' + esc(row['review_required'])
            + '; source assessment: ' + esc(a['assessment']) + '</p><p>Origin: '
            + esc('S3 repair round ' + str(row['repair_round']) if 'repair_round' in row else 'S2 retained')
            + '; reason: ' + esc(row['v3_reason']) + '</p>' + ''.join(citations) + '</article>')
    trace = {'s2_fork_sha256': result['s3']['s2_fork_sha256'],
             'repair_actions': result['s3']['repair_actions'],
             'analyst_review_warnings': result['analyst_review_warnings']}
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'">'
        '<title>EGIS-SOC final development review</title><style>'
        + (ROOT/'dashboard/w8_demo.css').read_text(encoding='utf-8')
        + '</style><body><h1>EGIS-SOC — ' + esc(result['case']) + '</h1>'
        '<p class="warning">PRIVATE DEVELOPMENT / NOT_GOLD. Read-only review view. '
        'No operational approval has been recorded. CFR/UCR/CSA: NA. '
        'Observed fields do not establish attack success, intent or causality.</p>'
        '<p>Inspect each cited source and repair. Record owner judgments separately in the review packet; '
        'this page does not save analyst decisions.</p>' + ''.join(sections)
        + '<section><h2>Repair trace and review warnings</h2><pre>'
        + esc(json.dumps(trace, indent=2, ensure_ascii=False)) + '</pre></section></body></html>')


def create(archive, dataset_root, output):
    manifest = runner.check(archive)
    result = json.loads((archive/'result.json').read_bytes())
    if manifest['source_kind'] == 'pds01':
        if dataset_root is None or output.parent.resolve() != (dataset_root/'development-experiments-v1').resolve():
            raise ValueError('private_output_required')
        data = runner.load_accepted_development_events(dataset_root/'reviewed-development-v1',
            dataset_root/'development-provisional-v1', result['case'])
    else:
        if output.parent.resolve() != (ROOT/'experiments').resolve():
            raise ValueError('synthetic_output_required')
        data, _ = runner._synthetic_case(result['case'])
    scope = dict(incident_id=data.incident_id, tenant_id=data.tenant_id)
    events = [data.resolve(eid, **scope) for eid in result['retrieved_evidence_ids']]
    packet = json.loads((archive/'review_packet.json').read_bytes())
    assert packet['claims'] == result['s2_claims'] + result['s3']['repair_actions']
    final = result['s3']['final_claims']
    assert len({r['claim_id'] for r in final}) == len(final)
    expected = [r for r in result['s2_claims'] if r['action'] == 'keep'] + [r for r in
        result['s3']['repair_actions'] if r['result'] == 'reverified_supported']
    assert final == expected
    assert runner._sha(runner.canonical_bytes(result['s2_fork'])) == result['s3']['s2_fork_sha256']
    report = (archive/'report.md').read_text(encoding='utf-8')
    assert [line for line in report.splitlines() if line.startswith('- ')] == [
        '- ' + r['claim_text'] + ' [' + ', '.join(r['citation_ids']) + ']' for r in final]
    assessments = [assess(r, events, result['retrieved_evidence_ids']) for r in final]
    for a, row in zip(assessments, final):
        a['origin'] = 'S3_repair' if 'repair_round' in row else 'S2_retained'
    summary = dict(case=result['case'], provenance=PROVENANCE,
        final_count=len(final), source_supported_count=sum(a['assessment'] == 'source_supported_observed_field' for a in assessments),
        valid_citations_count=sum(a['citation_valid'] for a in assessments),
        repair_count=sum(a['origin'] == 'S3_repair' for a in assessments),
        timestamp_asserted_count=sum(a['timestamp_asserted'] for a in assessments),
        outcome_asserted_count=sum(a['outcome_asserted'] for a in assessments),
        owner_review_claim_ids=[a['claim_id'] for a in assessments],
        official_metrics={'CFR': None, 'UCR': None, 'CSA': None},
        limitation='Exact field/source consistency only; no independent semantic gold or critical-fact completeness judgment.')
    output.mkdir(exist_ok=False)
    payload = dict(summary=summary, assessments=assessments,
                   input_archive_manifest_sha256=sha(archive/'manifest.json'))
    (output/'assessment.json').write_text(json.dumps(payload, indent=2), encoding='utf-8')
    (output/'review.html').write_text(render(result, assessments, events), encoding='utf-8')
    pins = dict(input_archive=str(archive.resolve()), input_manifest_sha256=sha(archive/'manifest.json'),
        sources={n: sha(ROOT/n) for n in ('scripts/final_claim_review.py', 'dashboard/w8_demo.css')},
        files={n: sha(output/n) for n in ('assessment.json', 'review.html')})
    (output/'manifest.json').write_text(json.dumps(pins, indent=2), encoding='utf-8')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--dataset-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        manifest = json.loads((args.output/'manifest.json').read_bytes())
        archive = Path(manifest['input_archive'])
        runner.check(archive)
        assert sha(archive/'manifest.json') == manifest['input_manifest_sha256']
        for n, digest in manifest['sources'].items():
            assert sha(ROOT/n) == digest
        for n, digest in manifest['files'].items():
            assert sha(args.output/n) == digest
        print('PASS source assessment/view integrity')
    else:
        if args.archive is None:
            parser.error('--archive required')
        print(json.dumps(create(args.archive, args.dataset_root, args.output)))


if __name__ == '__main__':
    main()
