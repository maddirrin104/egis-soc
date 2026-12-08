"""Synthetic JSON engineering preview; no live SIEM or source qualification UI."""
import json
import os
import urllib.request
from urllib.parse import urlsplit
import streamlit as st


def main():
    st.set_page_config(page_title='EGIS-SOC engineering preview', layout='wide')
    st.title('EGIS-SOC · Engineering preview')
    st.warning('NOT OPERATIONALLY ACCEPTED · V6 Structured provisional demo · Final model NOT SELECTED')
    base = os.environ.get('EGIS_V6_API_URL', 'http://127.0.0.1:8772')
    origin = urlsplit(base)
    if (origin.scheme != 'http' or origin.hostname != '127.0.0.1' or not origin.port
            or origin.path or origin.query or origin.fragment or origin.username or origin.password):
        st.error('API must use a loopback HTTP origin')
        return

    def api(path, value=None):
        request = urllib.request.Request(base + path,
            data=None if value is None else json.dumps(value, allow_nan=False).encode(),
            headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.load(response)

    try:
        health = api('/api/runtime/health')
        st.caption('Verifier: ' + health['verifier'] + ' · Mandatory analyst review · No automatic admission')
        fixture = api('/api/preview/example')
        st.download_button('Download synthetic incident example', json.dumps(fixture, indent=2),
                           file_name='synthetic-incident.json', mime='application/json')
        st.info('Import accepts only explicitly declared, already-normalized synthetic bundles (max 32 KiB, 3 events). Real/HOLD telemetry is not admitted here.')
        upload = st.file_uploader('Synthetic incident JSON', type=['json'], max_upload_size=1)
        if st.button('Validate and import JSON'):
            if upload is None:
                st.error('Choose a synthetic JSON file first')
            else:
                raw = upload.getvalue()
                if len(raw) > 32768:
                    st.error('Bundle exceeds 32 KiB')
                else:
                    # API performs authoritative strict parsing/scope/hash checks.
                    from egis_soc.engineering_preview import parse_bundle
                    bundle = parse_bundle(raw)
                    st.session_state['preview_source'] = api('/api/preview/import', bundle.model_dump())['source']
                    st.success('Imported synthetic input; no research source admitted')
        if st.button('Generate, verify and recheck repairs'):
            with st.spinner('Running the pinned local models'):
                result = api('/api/runtime/runs', {'source': st.session_state.get('preview_source', 'synthetic')})
                st.session_state['preview_run'] = result['run_id']
        existing = st.text_input('Existing run ID (reopen without model calls)')
        if st.button('Open saved report'):
            if len(existing) != 32 or any(c not in '0123456789abcdef' for c in existing):
                st.error('Expected a 32-character archive ID')
            else:
                api('/api/runtime/runs/' + existing)
                st.session_state['preview_run'] = existing
        run_id = st.session_state.get('preview_run')
        if not run_id:
            return
        result = api('/api/runtime/runs/' + run_id)
        report = result['report']
        st.text(report['incident_id'] + ' · ' + report['review_status'])
        claims, evidence, omission, review = st.tabs(['Claims', 'Evidence', 'Omissions / repairs', 'Analyst assessment'])
        with claims:
            for claim in report['claims']:
                st.text(claim['text'])
                st.text(claim['prediction'] + ' · ' + ', '.join(claim['citation_ids']))
                with st.expander('Verification trace ' + claim['claim_id']):
                    st.json(claim)
            st.subheader('Retained S3 draft (not analyst-approved)')
            for claim in report['s3_claims']:
                st.text(claim['text'])
            exported = api('/api/preview/export/' + run_id)
            st.download_button('Export input, report and assessments', json.dumps(exported, indent=2, ensure_ascii=False),
                               file_name='engineering-preview-report.json', mime='application/json')
        with evidence:
            st.caption('A valid citation is not sufficient proof of factual support.')
            for event in report['evidence']:
                with st.expander(event['evidence_id']):
                    st.json(event)
        with omission:
            st.caption('Source-only operational inventory, not independently annotated critical facts.')
            st.json(report['repair_history'])
            st.json(report['omissions_after'])
        with review:
            st.caption('Authenticated local assessment binds the immutable report; it is not operational acceptance or research gold.')
            if health['review_mutations'] == 'DISABLED':
                st.info('Configure the existing local reviewer identity before recording an assessment.')
            else:
                with st.form('preview_assessment', clear_on_submit=True):
                    password = st.text_input('Reviewer password', type='password')
                    reason = st.text_area('Evidence-grounded assessment reason')
                    disposition = st.selectbox('Assessment', ['needs_changes', 'reviewed_with_warnings', 'rejected'])
                    submitted = st.form_submit_button('Record authenticated assessment')
                if submitted:
                    token = api('/api/runtime/login', {'password': password})['token']
                    try:
                        record = api('/api/runtime/runs/' + run_id + '/review', {
                            'token': token, 'expected_version': result['review_version'],
                            'report_sha256': result['manifest']['report_sha256'],
                            'reason': reason, 'disposition': disposition})
                        st.json(record)
                    finally:
                        api('/api/runtime/logout', {'token': token})
    except (OSError, ValueError, KeyError):
        st.error('Request failed; no mock result or automatic approval was substituted.')


if __name__ == '__main__':
    main()
