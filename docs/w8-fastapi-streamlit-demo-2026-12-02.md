# Local FastAPI and Streamlit analyst demo

This optional interface reuses the W8 synthetic pipeline, report routes, scoped evidence lookup, and local authenticated review store. It exposes only `SYN-W8-POSITIVE` and `SYN-W8-NEGATIVE`. It has no live Splunk connection, actual archive loading, independent gold, or confirmatory experiment.

## Install and run

From the repository root in PowerShell, using Python 3.14.7:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-w8-ui.txt
$env:PYTHONPATH = '.;src;scripts'
& .\.venv\Scripts\python.exe -m api.w8_fastapi_server --port 8769
```

In a second terminal from the repository root:

```powershell
$env:EGIS_API_URL = 'http://127.0.0.1:8769'
& .\.venv\Scripts\python.exe -m streamlit run dashboard/w8_streamlit.py --server.address 127.0.0.1 --server.port 8501
```

Open <http://127.0.0.1:8501>. Select an incident to view the draft, final claims, citations, source evidence, operational omission candidates, repair traces, and report JSON export. The API health response is at <http://127.0.0.1:8769/api/health>. Both processes should remain bound to loopback. The UI checks that its API origin is `127.0.0.1` HTTP.

## Optional local analyst decisions

Use the same single-owner review setup as the existing W8 browser demo. Generate the password verifier and create a private external directory:

```powershell
$env:PYTHONPATH = '.;src;scripts'
$env:EGIS_REVIEWER_ID = 'local-owner'
$env:EGIS_REVIEW_PASSWORD_HASH = (& .\.venv\Scripts\python.exe scripts/w8_review_password.py)
$env:EGIS_REVIEW_SESSION_SECONDS = '900'
$env:EGIS_REVIEW_DIR = (& powershell -NoProfile -File scripts/w8_review_dir.ps1 -Create)
& .\.venv\Scripts\python.exe -m api.w8_fastapi_server --port 8769
```

The server checks the external directory ACL before enabling review. The Streamlit UI signs in, reads numbered report versions and audit records, and submits explicit decisions to the existing authenticated review store. The bearer token lives in Streamlit session state. Local review decisions do not create independent annotations or evaluation gold. Keep the review directory and password verifier outside Git.

## Validate

```powershell
$env:PYTHONPATH = '.;src;scripts;tests'
& .\.venv\Scripts\python.exe -B -m unittest test_w8_fastapi -q
& .\.venv\Scripts\python.exe -B scripts/check_engineering_release.py
```

The existing WSGI API remains available on port 8768. This adapter does not replace its routes or change the released pipeline. Live Splunk to final-report integration remains a separate, owner-authorized task after custody and source admission.
