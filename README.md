# EGIS-SOC

**Evidence-grounded incident summaries for SOC analysts.** EGIS-SOC starts with an already triaged incident bundle, retrieves evidence within its incident and tenant, checks atomic claims and citations, screens for omitted source facts, and prepares a report for analyst review. It does not detect incidents from an unbounded stream or remediate systems.

> **Current release scope:** a reproducible **synthetic, offline engineering demo** with an opt-in local-model diagnostic. The default draft is authored and its NLI logits are fixed test values. Historical actual-model positive/negative v6 runs retained zero final natural claims. A narrow new synthetic train case retains one natural claim with **injected** adapters. One fresh actual Qwen/NLI train case generated a cited claim but again retained zero: the wording omitted fields required by the closed grammar. W2 development pilots are accepted for `AI_ASSISTED_SOLO_DEVELOPMENT / NOT_GOLD`; original M1 and confirmatory research remain open. No real Splunk search was run.

## What you can run

| Capability | Current state |
| --- | --- |
| Incident-scoped W1/W3 retrieval → W4/W5 verification, omission check, controlled repair and report | Two allowlisted synthetic cases; positive and negative paths tested |
| Browser report view and JSON export | Local WSGI server on `127.0.0.1:8768` |
| Analyst review | Optional single-owner login, expiring bearer session, immutable report versions and audit records in an external private directory |
| Actual local LLM/NLI inference | Exact pinned Qwen and NLI ran on positive/negative v6 and one new natural train case; each has 0 promoted final claims, with explicit review traces |
| Narrow natural logon grounding | One complete six-field proposition, one same-incident citation, exact deterministic source check, then unchanged V3/S2; other wording abstains |
| Real Splunk | **Not run**; separate source-use and custody gates apply |
| Confirmatory RQ1–RQ3 | **Not run**; independent gold, Environment B, D-032 and W7 calibration remain open |

The positive fixture produces one source-exact Supported final claim citing E-P2. The negative fixture removes a Contradicted claim, abstains on an Insufficient causal claim, flags an unmentioned source fact and re-verifies a controlled synthetic addition. These are integration observations, not accuracy or safety measurements.

## Offline quick start (Windows)

Tested locally with Python 3.14.7 and Pydantic 2.14.1. Run from the repository root in PowerShell:

```powershell
py -3.14 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-w8-offline.txt
$env:PYTHONPATH = 'src;scripts'
& .\.venv\Scripts\python.exe scripts/w8_offline_demo.py --output experiments/w8_02_synthetic_demo_v17 --check
& .\.venv\Scripts\python.exe scripts/w8_demo_server.py --port 8768
```

Open <http://127.0.0.1:8768/>, choose **Positive evidence case** or **Unsupported claim and omission case**, then select **Run pipeline**. The offline mode needs no Splunk account, network service, model weights or reviewer credentials. Review mutations stay disabled until configured. If your Python launcher does not provide `py -3.14`, create the virtual environment with a local Python 3.14 interpreter.

The current create-only offline archive is [`experiments/w8_02_synthetic_demo_v17/`](experiments/w8_02_synthetic_demo_v17/). Check it with `scripts/w8_offline_demo.py --output experiments/w8_02_synthetic_demo_v17 --check`. The checker verifies report bytes, fixed fixtures, source files and dependencies, then replays both cases with only nondeterministic repair timing normalized. Create another archive only at a new output path; do not replace historical versions.

## Optional authenticated local review

This is a single-owner **synthetic review** workflow. It uses no built-in username, password or secret. Generate a password verifier interactively and create a user-restricted directory outside Git:

```powershell
$env:PYTHONPATH = 'src;scripts'
$env:EGIS_REVIEWER_ID = 'local-owner'
$env:EGIS_REVIEW_PASSWORD_HASH = (& .\.venv\Scripts\python.exe scripts/w8_review_password.py)
$env:EGIS_REVIEW_SESSION_SECONDS = '900'
$env:EGIS_REVIEW_DIR = (& powershell -NoProfile -File scripts/w8_review_dir.ps1 -Create)
& .\.venv\Scripts\python.exe scripts/w8_demo_server.py --review-dir $env:EGIS_REVIEW_DIR --port 8768
```

Keep the resulting directory path for later starts: the create helper refuses to overwrite it, and the server checks its Windows ACL before enabling review. The ACL permits only the owner, SYSTEM and Administrators. Keep the password verifier and review records out of the repository. [`.env.example`](.env.example) lists configuration keys with blank secrets; the application does not load it automatically.

The browser holds its random bearer token only in memory. Sessions expire after 60–3600 seconds (default 900) and logout revokes them. No cookies are used. Review actions create numbered immutable snapshots linked to the previous version and a report-bound audit record. The original evidence, citations and verification trace remain unchanged. A hash chain detects many accidental or partial changes; local storage is not tamper-proof against a privileged actor. Claim-change requests are review notes until separately re-verified. Approval never creates evaluation gold.

## Tests and reproducibility

The minimal offline dependency is in [`requirements-w8-offline.txt`](requirements-w8-offline.txt). The optional [full development requirements](requirements-w8.txt) include the existing pinned scikit-learn, PyTorch and Transformers versions plus tested SciPy and psutil versions. Installing packages does **not** download model weights through this demo. A clean dependency reinstall on another machine remains unverified.

```powershell
$env:PYTHONPATH = 'src;scripts'
& .\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_w8_*.py' -v
& .\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py' -q
& .\.venv\Scripts\python.exe scripts/w8_offline_demo.py --output experiments/w8_02_synthetic_demo_v17 --check
& .\.venv\Scripts\python.exe scripts/w6_synthetic_profile.py --check
& .\.venv\Scripts\python.exe scripts/w7_synthetic_infra.py --check
& .\.venv\Scripts\python.exe scripts/w8_natural_train_demo.py --check
& .\.venv\Scripts\python.exe scripts/w8_engineering_package.py --check
```

The synthetic [natural train fixture](tests/fixtures/w8_natural_train_v1.json) contains no authored support labels. Its [injected run](experiments/w8_natural_train_v1/) retains one cited natural logon claim after exact source-field and V3 checks. The separate [actual-model run](experiments/w8_natural_actual_v1/) generated one cited claim, but its wording omitted record ID and timestamp; V2 said Supported, V0/V3 Insufficient and S2 abstained. [Engineering package](experiments/w8_engineering_package_v6/) combines saved W4/W6/W7/W8 outputs, tables and limitations without another model call. A clean public checkout and reinstall remain unverified.

## Actual models, Splunk and research use

The opt-in W8 path reuses the W5 Ollama generator and W3/W4 V2/V3 verifier. It requires the pinned NLI revision in the **local cache** and will not download a model. The actual run command uses a new create-only directory:

```powershell
$env:PYTHONPATH = 'src;scripts'
$env:HF_HUB_CACHE = Join-Path $env:LOCALAPPDATA 'EGIS-SOC\model-cache\hub'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$output = 'experiments/w8_02_actual_positive_' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
& .\.venv\Scripts\python.exe scripts/w8_actual_demo.py --case positive --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --output $output
& .\.venv\Scripts\python.exe scripts/w8_actual_demo.py --check --output $output
```

Use a new output path for each attempt. To replay saved Qwen bytes without another LLM call, add `--replay-generation experiments/w8_02_actual_positive_v5/generation` to the create command and choose another new output path; the archive records the original response hash. A missing checkpoint creates a checkable blocked archive and returns a nonzero status. A successful archive can be loaded in the local UI with `scripts/w8_demo_server.py --actual-archive <archive-path>`; use a fresh external review directory if enabling authenticated review. The UI rejects blocked archives and distinguishes actual-model reports from the default deterministic report. The NLI adapter identifies `cross-encoder/nli-distilroberta-base` revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`; W8 fixed logits are **not** execution of that revision. See the [W8-02D report](docs/w8-02d-citation-aware-engineering-2026-11-19.md) and [adapter card](docs/model-cards/w8-02-actual-adapters.md).

The W8 Splunk transport is opt-in, read-only and tested with a fake transport. It has no route into the offline report demo. A live read-only demonstration needs explicit owner authorization, restricted Splunk role/indexes, secure credentials, source-specific rights and custody, approved W2 ingestion, and reviewed incident/tenant boundaries. **Real Splunk demo: not run.**

The [research protocol](docs/research-protocol.md) and [annotation guidelines](docs/annotation-guidelines.md) govern any later evaluation. W2 accepted development pilots are `NOT_GOLD`; original M1, real W4-05/W5-09, D-032 approval, independent Environment B and official W7 calibration remain open. Synthetic per-class metrics in the engineering package describe authored train answers only and cannot establish confirmatory Macro-F1, CFR, UCR, CSA, confidence intervals, analyst-time gain or OOD effectiveness. The [paper skeleton](docs/w8-01-paper-skeleton-2026-11-15.md) leaves confirmatory results blank.

## PDS-01 academic feasibility handoff (2026-11-27)

The [academic feasibility report](docs/w8-academic-feasibility-report-2026-11-27.md) and [internal demo instructions](docs/w8-pds01-development-demo-2026-11-27.md) summarize the accepted PDS-01 development cohort, retrieval and V0–V3 diagnostics, ten-case actual-model baseline, versioned structured-field candidate, measured negative results and archive checks. The candidate's 18-case matched synthetic train comparison is an engineering diagnostic; its ten PDS-01 actual-model development runs retained 49 source-field claims without independent semantic judgments. All PDS-01 outputs remain `AI_ASSISTED_SOLO_DEVELOPMENT / NOT_GOLD` in one `PDS01_ALL` lineage component. CFR/UCR/CSA are NA. The owner approved D-038 internal Academic Feasibility Completion; D-032 confirmatory method lock remains proposed. See the [final acceptance record](docs/w8-academic-feasibility-acceptance-2026-11-27.md) and [approved amendment](docs/d038-academic-feasibility-scope-amendment-v1-2026-11-27.md). The old Internal RC remains sealed and separate.

## Data and release boundaries

Keep raw telemetry, private source/custody records, credentials, review logs, model caches, sealed gold and test/OOD material outside a public package. The ignore rules are only a convenience, not access control. Review an exact file allowlist and staged diff before publication; the [public-safe checklist](docs/w8-01-public-safe-checklist.md) records remaining checks. The public demo is a synthetic subset, while the local working tree has additional uncommitted/private W2–W7 work.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `ModuleNotFoundError` during tests | Set `PYTHONPATH=src;scripts` in the same PowerShell session. |
| Review returns 403 | Configure both reviewer environment variables and a private external review directory. The offline report remains available. |
| Review returns 401 | Sign in again after expiry or logout. |
| Review storage fails validation | Check its ACL and audit/version files; do not overwrite a partial or tampered store automatically. |
| Archive reports drift | Keep the old archive intact, inspect changed source/fixtures, and create a new version at a new path. |
| No model or Splunk service | Use the offline demo; neither service is required. |
