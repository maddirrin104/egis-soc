"""Transport/check existing Operational48 review; never fabricate references or infer."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from operational_component_validation import actual_review, verify_files
from operational_readiness import private_folder, write_new, file_pins

BASE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
PACKET = BASE / 'operational-blind-development-20261203-01'
PACKET_SHA = '5a14678bb4a7147dd4d704a006186a290dce418b71cddf1fff9f3214be277dce'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect_review(value, claims, sources, manifest_sha, origin):
    if origin not in {'original_blank', 'owner_supplied_export', 'ai_assisted_exploratory'}:
        raise ValueError('explicit_reference_origin_required')
    if value.get('packet_manifest_sha256') != manifest_sha:
        raise ValueError('review_packet_binding_failed')
    rows = value.get('claims', [])
    reviewed_sources = value.get('sources', [])
    if len(rows) != len(claims) or len(reviewed_sources) != len(sources):
        raise ValueError('complete_original_membership_required_even_for_partial_import')
    for row, original in zip(rows, claims):
        if any(row.get(k) != original[k] for k in ('pair_id', 'text', 'citation_ids', 'incident_id', 'tenant_id', 'evidence')):
            raise ValueError('immutable_claim_or_evidence_changed')
    for row, original in zip(reviewed_sources, sources):
        if any(row.get(k) != original[k] for k in ('group', 'incident_id', 'tenant_id', 'evidence')):
            raise ValueError('immutable_source_scope_changed')
        allowed = {e['evidence_id'] for e in original['evidence']}
        for fact in row.get('independent_critical_facts', []):
            if not isinstance(fact, dict) or not isinstance(fact.get('evidence_ids'), list) or not fact['evidence_ids'] or not set(fact['evidence_ids']) <= allowed:
                raise ValueError('fact_foreign_or_missing_evidence_binding')
    if origin == 'original_blank' and any(r.get('reference_label') is not None or r.get('reviewer') is not None for r in rows):
        raise ValueError('original_blank_must_remain_blank')
    if origin == 'ai_assisted_exploratory' and any(
            r.get('reviewer') or r.get('reviewed_utc') or r.get('annotation_status') == 'HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD'
            for r in [*rows, *reviewed_sources]):
        raise ValueError('ai_reference_must_not_impersonate_human_review')
    complete = [r for r in rows if all(r.get(k) for k in ('reference_label', 'reviewer', 'reviewed_utc', 'reason', 'exact_evidence_spans', 'atomicity', 'criticality', 'citation_support'))]
    source_complete = [r for r in reviewed_sources if r.get('reviewer') and r.get('reviewed_utc')
        and r.get('status') == 'HUMAN_SOURCE_FIRST_DEVELOPMENT_REVIEW'
        and (r.get('independent_critical_facts') or r.get('no_critical_facts_reason'))]
    reason = 'ACTUAL_OWNER_SUBMISSION_AND_REVIEWER_PROVENANCE_STILL_REQUIRED'
    structural = False
    if origin == 'owner_supplied_export':
        try:
            actual_review(value, claims, sources, manifest_sha)
            structural = True
            reason = 'STRUCTURE_PASSES_NOT_AUTHENTICATION_OF_A_HUMAN'
        except (ValueError, TypeError, KeyError) as error:
            reason = str(error)
    return {'origin': origin, 'original_claim_count': len(claims), 'source_sections': len(sources),
        'declared_complete_claim_rows': len(complete) if origin == 'owner_supplied_export' else 0,
        'declared_complete_source_rows': len(source_complete) if origin == 'owner_supplied_export' else 0,
        'source_first_missing_groups': [r['group'] for r in reviewed_sources if r not in source_complete],
        'incomplete_claim_ids': [r['pair_id'] for r in rows if r not in complete],
        'atomicity_distribution': dict(Counter(r.get('atomicity') or 'UNREVIEWED' for r in rows)),
        'structurally_valid_for_existing_guarded_checker': structural,
        'human_identity_or_actual_response_authenticated_by_this_tool': False,
        'independent_gold': False, 'independent_acceptance': False,
        'machine_scoring_performed': False, 'eligibility_reason': reason,
        'compound_claim_policy': 'BLOCK_ALL_48_UNTIL_VERSIONED_BLIND_ATOMIZATION_NOT_FORCE_ATOMIC_OR_DROP_CASES',
        'fact_coverage': 'REQUIRES_LOCKED_SOURCE_FIRST_FACTS_AND_EXACT_SAVED_S2_S3_REPORT_SCOPE',
        'repair_correctness': 'REQUIRES_ACTUAL_SUPPORT_CITATION_AND_PREDECESSOR_JUDGMENTS',
        'metrics': {'CFR': None, 'UCR': None, 'CSA': None, 'omission_rate': None,
                    'introduced_unsupported': None, 'repair_effectiveness': None}}


def run(review=None, origin='original_blank', output=None):
    raw = (PACKET / 'manifest.json').read_bytes()
    if digest(raw) != PACKET_SHA:
        raise ValueError('sealed_original_packet_changed')
    verify_files(PACKET)
    claims = json.loads((PACKET / '02-blind-claims.json').read_bytes())
    sources = json.loads((PACKET / '01-source-first.json').read_bytes())
    if review is None:
        if origin != 'original_blank':
            raise ValueError('review_path_required_for_import')
        value = {'packet_manifest_sha256': PACKET_SHA, 'sources': sources, 'claims': claims}
        review_raw = None
    else:
        if origin == 'original_blank':
            raise ValueError('explicit_import_origin_required')
        review_raw = Path(review).read_bytes()
        value = json.loads(review_raw)
    status = inspect_review(value, claims, sources, PACKET_SHA, origin)
    status.update(packet_manifest_sha256=PACKET_SHA, reference_sha256=digest(review_raw) if review_raw else None,
                  recorded_utc=datetime.now(timezone.utc).isoformat(), original_packet_modified=False)
    if output is not None:
        out = private_folder(output)
        if review_raw is not None:
            # Exact supplied export preserved; no invented reviewer/time/labels.
            with (out / 'supplied-review.json').open('xb') as stream:
                stream.write(review_raw)
        write_new(out / 'status.json', status)
        write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': digest(Path(__file__).read_bytes())})
    print(json.dumps(status, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--review', type=Path)
    p.add_argument('--origin', choices=['original_blank', 'owner_supplied_export', 'ai_assisted_exploratory'], default='original_blank')
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    run(a.review, a.origin, a.output)
