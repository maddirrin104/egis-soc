"""Streamlit integration tests with explicit HTTP doubles, not model results."""
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from egis_soc.offline_v6 import V6Config, run_pipeline
from egis_soc.operational_runtime import smoke_data
from test_offline_v6 import Generator, Verifier


class StreamlitTests(unittest.TestCase):
    def test_all_tabs_export_and_review_disabled_render(self):
        from streamlit.testing.v1 import AppTest
        report = run_pipeline(smoke_data(), V6Config.load(), generator=Generator(), verifier=Verifier())
        result = {"run_id": "a" * 32, "report": report, "manifest": {"report_sha256": "0" * 64}, "review_version": 0}
        def response(request, **kwargs):
            payload = ({"verifier": "v6-compact", "review_mutations": "DISABLED"}
                       if request.full_url.endswith("/health") else result)
            return io.BytesIO(json.dumps(payload).encode())
        path = Path(__file__).resolve().parents[1] / "dashboard/offline_v6.py"
        with patch("urllib.request.urlopen", side_effect=response):
            app = AppTest.from_file(str(path)).run()
            self.assertEqual(len(app.exception), 0)
            app.button[0].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual([t.label for t in app.tabs], ["Claims", "Evidence", "Omissions / repairs", "Review"])
            self.assertTrue(any("authenticated reviewer" in i.value for i in app.info))
            self.assertEqual(app.session_state["v6_run"]["report"]["execution"], "INJECTED_TEST_DOUBLES")

    def test_connection_failure_is_explicit(self):
        from streamlit.testing.v1 import AppTest
        path = Path(__file__).resolve().parents[1] / "dashboard/offline_v6.py"
        with patch("urllib.request.urlopen", side_effect=OSError("TEST-ONLY-OFFLINE")):
            app = AppTest.from_file(str(path)).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("No mock result" in i.value for i in app.error))


if __name__ == "__main__":
    unittest.main()
