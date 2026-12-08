"""Synthetic import/API/UI security. Test doubles are not model or human results."""
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from egis_soc.engineering_preview import example, parse_bundle, config
from egis_soc.offline_v6 import run_pipeline
from test_offline_v6 import Generator, Verifier


class BundleTests(unittest.TestCase):
    def test_example_roundtrip_and_structured_opt_in(self):
        bundle = parse_bundle(example().model_dump_json().encode())
        self.assertEqual(bundle.data().source_dataset, 'synthetic')
        self.assertEqual(config().record['verifier'], 'v6-structured')

    def test_scope_digest_provider_time_and_gold_fail_closed(self):
        for field, value in [('tenant_id', 'FOREIGN'), ('incident_id', 'FOREIGN'),
            ('raw_sha256', '0'*64), ('provider', 'OTHER'), ('timestamp_utc', '2026-01-01T01:00:00')]:
            raw = example().model_dump()
            raw['events'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                parse_bundle(json.dumps(raw).encode())
        for key in ['gold_fact', 'human_label', 'prediction', 'expected', 'criticality']:
            raw = example().model_dump()
            raw['events'][0]['event_data'][key] = 'forbidden'
            with self.subTest(key=key), self.assertRaises(ValueError):
                parse_bundle(json.dumps(raw).encode())

    def test_real_sources_untriaged_duplicates_and_size_rejected(self):
        for name, value in [('source_kind', 'BOTSV3'), ('already_triaged', False)]:
            raw = example().model_dump(); raw[name] = value
            with self.assertRaises(ValueError):
                parse_bundle(json.dumps(raw).encode())
        raw = example().model_dump(); raw['events'] *= 2
        with self.assertRaises(ValueError):
            parse_bundle(json.dumps(raw).encode())
        with self.assertRaises(ValueError):
            parse_bundle(b' '*32769)

    def test_duplicate_JSON_keys_and_nonfinite_rejected(self):
        with self.assertRaises(ValueError):
            parse_bundle(b'{"source_kind":"synthetic","source_kind":"real"}')
        with self.assertRaises(ValueError):
            parse_bundle(b'{"value":NaN}')


class APITests(unittest.TestCase):
    def client(self, root, identity=None):
        from api.engineering_preview import build_app
        from fastapi.testclient import TestClient
        with patch('api.offline_v6.ReviewIdentity.from_environment', return_value=identity):
            return TestClient(build_app(root), base_url='http://127.0.0.1:8772')

    def test_import_run_export_without_private_PDS_custody(self):
        with tempfile.TemporaryDirectory() as tmp, self.client(Path(tmp)) as client:
            imported = client.post('/api/preview/import', json=example().model_dump())
            self.assertEqual(imported.status_code, 200)
            report = run_pipeline(example().data(), config(), generator=Generator(), verifier=Verifier())
            with patch('api.engineering_preview.run_pipeline', return_value=report), \
                    patch('scripts.phase4_development_replay.check_development_custody', side_effect=AssertionError('must not access private sources')):
                result = client.post('/api/runtime/runs', json={'source': imported.json()['source']})
            self.assertEqual(result.status_code, 200)
            run_id = result.json()['run_id']
            exported = client.get('/api/preview/export/' + run_id)
            self.assertEqual(exported.status_code, 200)
            self.assertFalse(exported.json()['research_gold'])
            self.assertEqual(exported.json()['assessments'], [])
            (Path(tmp)/run_id/'input.json').write_text('{}')
            self.assertEqual(client.get('/api/preview/export/' + run_id).status_code, 409)

    def test_untrusted_inputs_origin_body_limits_and_no_echo(self):
        with tempfile.TemporaryDirectory() as tmp, self.client(Path(tmp)) as client:
            raw = example().model_dump(); raw['private_password'] = 'SENSITIVE-TEST-MARKER'
            response = client.post('/api/preview/import', json=raw)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn('SENSITIVE-TEST-MARKER', response.text)
            self.assertEqual(client.post('/api/preview/import', content='{}', headers={'content-type':'text/plain'}).status_code, 415)
            self.assertEqual(client.post('/api/preview/import', content='x'*32769, headers={'content-type':'application/json'}).status_code, 413)
            self.assertEqual(client.get('/api/preview/example', headers={'host':'evil.example'}).status_code, 403)
            self.assertEqual(client.post('/api/preview/import', json=raw, headers={'origin':'https://evil.example'}).status_code, 403)
            self.assertEqual(client.post('/api/runtime/runs', json={'source':'SOCBED'}).status_code, 400)

    def test_backend_failure_not_echoed_or_replaced(self):
        with tempfile.TemporaryDirectory() as tmp, self.client(Path(tmp)) as client:
            with patch('api.engineering_preview.run_pipeline', side_effect=RuntimeError('PRIVATE_BACKEND_DETAILS')):
                response = client.post('/api/runtime/runs', json={})
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('PRIVATE_BACKEND_DETAILS', response.text)
            self.assertEqual(list(Path(tmp).glob('*/report.json')), [])

    def test_genuine_assessment_auth_binding_stale_version_logout(self):
        from egis_soc.w8_auth import ReviewIdentity, make_password_hash
        identity = ReviewIdentity('SYNTHETIC-TEST-NOT-HUMAN', make_password_hash('synthetic-test-password'))
        with tempfile.TemporaryDirectory() as tmp, self.client(Path(tmp), identity) as client:
            report = run_pipeline(example().data(), config(), generator=Generator(), verifier=Verifier())
            with patch('api.engineering_preview.run_pipeline', return_value=report):
                result = client.post('/api/runtime/runs', json={}).json()
            url = '/api/runtime/runs/' + result['run_id'] + '/review'
            token = client.post('/api/runtime/login', json={'password':'synthetic-test-password'}).json()['token']
            action = {'token':token,'expected_version':0,'report_sha256':result['manifest']['report_sha256'],
                      'disposition':'reviewed_with_warnings','reason':'Synthetic test only, not owner review'}
            self.assertEqual(client.post(url, json=action).status_code, 200)
            self.assertEqual(client.post(url, json=action).status_code, 409)
            exported = client.get('/api/preview/export/' + result['run_id']).json()
            self.assertEqual(len(exported['assessments']), 1)
            self.assertEqual(exported['operational_acceptance'], 'NOT_GRANTED')
            client.post('/api/runtime/logout', json={'token':token})
            self.assertEqual(client.post(url, json=action).status_code, 401)


class UITests(unittest.TestCase):
    def test_actual_tabs_literal_text_export_and_disabled_review(self):
        from streamlit.testing.v1 import AppTest
        report = run_pipeline(example().data(), config(), generator=Generator(), verifier=Verifier())
        report['claims'][0]['text'] = '<script>synthetic untrusted literal</script>'
        result = {'run_id':'a'*32,'report':report,'manifest':{'report_sha256':'0'*64},'review_version':0}
        def reply(request, **kw):
            path = request.full_url
            value = ({'verifier':'v6-structured','review_mutations':'DISABLED'} if path.endswith('/health')
                else example().model_dump() if path.endswith('/example') else result)
            return io.BytesIO(json.dumps(value).encode())
        with patch('urllib.request.urlopen', side_effect=reply):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'dashboard/engineering_preview.py')).run()
            self.assertEqual(len(app.exception), 0)
            app.button[1].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.tabs), 4)
            self.assertTrue(any('<script>' in t.value for t in app.text))


if __name__ == '__main__':
    unittest.main()
