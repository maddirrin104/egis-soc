"""Full-source normalized-field duplicate/overlap extension; all SOCBED stays HOLD.

No executable archive members are extracted/executed. Privacy flags are excluded
before scoring; conflict provenance is preserved, never repaired by preference.
"""
from collections import Counter
import hashlib
import json
import zipfile

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES
from egis_soc.operational_runtime import load_source
from eval_public_acquire import BASE, OUT as ACQUISITION
from eval_socbed_prepare_v2 import normalize, safe_member, CREDENTIAL
from eval_population_bridge import fingerprint
from operational_readiness import write_new


def read(path): return json.loads(path.read_bytes())


def full_normalized_fingerprint(event):
    """Every normalized context/data field; excludes provenance/occurrence locators.

    Equality here is explicitly normalized-field equality, NOT raw-event equality.
    """
    return sha(json_bytes({k:plain(event.get(k)) for k in
        ('host','provider','channel','event_id','timestamp_utc','event_data')}))


def run(out):
    archive=ACQUISITION/'socbed/dataset.zip'
    archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive_sha!='7eda65f08bbe6f274c1feff178ae132cfd0e8edbdf0a10ef08321259b6facc54':
        raise ValueError('IMMUTABLE_SOCBED_ARCHIVE_REQUIRED')
    # Entire accepted PDS development population, not just its diagnostic reservoir.
    pds_raw=set(); pds_full=set(); pds_projection=set(); pds_count=0
    for group in sorted(ACCEPTED_FILE_HASHES):
        data=load_source(group)
        for e in data.events:
            pds_count+=1; pds_raw.add(e['raw_sha256']); pds_full.add(full_normalized_fingerprint(e)); pds_projection.add(fingerprint(e))
    old=read(BASE/'final-quality-diagnosis-20261205-01/SOCBED-full-mechanical-qualification.json')
    expected_members={r['member']:r['sha256'] for r in old['member_checks']}
    counts=Counter(); full=Counter(); overlap=Counter(); member_checks=[]
    with zipfile.ZipFile(archive) as z:
        names=sorted(name for name in z.namelist() if safe_member(name))
        if set(names)!=set(expected_members): raise ValueError('EXACT40_SOCBED_MEMBERS_REQUIRED')
        for index,name in enumerate(names,1):
            member_sha=hashlib.sha256()
            with z.open(name) as stream:
                for ordinal,raw in enumerate(stream,1):
                    member_sha.update(raw); counts['raw']+=1
                    flagged=bool(CREDENTIAL.search(raw.decode('utf-8',errors='replace')))
                    counts['credential_like_raw']+=int(flagged)
                    try: event=normalize(raw,name,ordinal,archive_sha)
                    except (ValueError,TypeError,KeyError) as error:
                        reason=str(error) if isinstance(error,ValueError) and str(error).isidentifier() else type(error).__name__
                        counts['excluded_'+reason]+=1
                        continue
                    counts['normalized']+=1
                    if flagged:
                        counts['credential_like_normalized_excluded']+=1; continue
                    counts['mechanical_nonflagged_all_HOLD']+=1
                    fp=full_normalized_fingerprint(event); full[fp]+=1
                    overlap['raw_overlap_occurrences_vs_full_PDS']+=int(event['raw_sha256'] in pds_raw)
                    overlap['all_normalized_fields_overlap_occurrences_vs_full_PDS']+=int(fp in pds_full)
                    overlap['legacy_projection_overlap_occurrences_vs_full_PDS']+=int(fingerprint(event) in pds_projection)
            if member_sha.hexdigest()!=expected_members[name]: raise ValueError('IMMUTABLE_MEMBER_DRIFT')
            member_checks.append({'member':name,'sha256':member_sha.hexdigest(),'records':ordinal})
            if index%10==0: print(json.dumps({'socbed_full_overlap_members':index,'of':40}),flush=True)
    if counts['raw']!=old['counts']['raw'] or counts['credential_like_raw']!=old['counts']['credential_like_all_raw'] or counts['normalized']!=old['counts']['normalized']:
        raise ValueError('SOURCE_ACCOUNTING_DRIFT')
    packet=read(BASE/'final-quality-diagnosis-20261205-01/AI-review-packet.json')
    # Packet is pinned separately. Preserve it and all null actual-human fields.
    boundaries=read(BASE/'socbed-run-boundary-metadata-20261204-01/run-boundaries.json')
    result={'status':'HOLD_NO_AUTOMATIC_INCIDENT_OR_LINEAGE_ADMISSION','source_archive_sha256':archive_sha,
        'counts':dict(counts),'privacy_flag_is_not_confirmed_real_credential':True,
        'Details_conflicts_remain_quarantined':old['normalization_quarantine'].get('MESSAGE_STRUCTURED_FIELD_CONFLICT'),
        'full_normalized_field_duplicates':{'occurrences':sum(full.values()),'unique_groups':len(full),
            'repeated_groups':sum(n>1 for n in full.values()),'extra_occurrences':sum(n-1 for n in full.values())},
        'full_field_fingerprint_scope':'ALL_NORMALIZED_EVENT_DATA_AND_FIVE_CONTEXT_FIELDS_NOT_ALL_ORIGINAL_RAW_FIELDS',
        'cross_corpus_overlap':dict(overlap),'PDS_records_scanned':pds_count,
        'overlap_scope':'ALL_NONFLAGGED_NORMALIZED_SOCBED_VS_ALL_ACCEPTED_PDS_NOT_ONLY2335_RESERVOIR',
        'overlap_does_not_prove_template_ancestry_or_dataset_D_independence':True,
        'member_checks':member_checks,'timezone_explicit_metadata_records':sum(r['timezone_explicit'] for r in boundaries['metadata_records']),
        'original_run_identity_basis':boundaries['original_run_identity_basis'],
        'scenario_membership':'HOLD_NO_GENUINE_REVIEWED_TRIAGED_BOUNDARIES',
        'independent_components_qualified':0,'qualified_incidents':0,'scoring_eligible_records':0,
        'sampling_policy':'NO_SAMPLING_OR_SPLIT_BEFORE_LINEAGE_BOUNDARY_PRIVACY_REVIEW;WHOLE_COMPONENT_SEPARATION_REQUIRED',
        'review_packet_sha256':sha((BASE/'final-quality-diagnosis-20261205-01/AI-review-packet.json').read_bytes()),
        'existing_review_packet_reused_without_modification':True,'actual_human_judgments_written':0,
        'new_source_claims':'NOT_CREATED_QUALIFICATION_NOT_MET','raw_source_modified':False}
    write_new(out/'socbed-qualification-extension.json',result)
    return result
