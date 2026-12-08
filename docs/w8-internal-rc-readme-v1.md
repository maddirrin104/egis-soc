# EGIS-SOC — Offline Synthetic Engineering MVP (Internal RC)

**INTERNAL USE ONLY — LOCAL DEVELOPMENT, TESTING, DEMONSTRATION AND ARCHIVAL.** This package grants no public redistribution license. See [internal-use notice](INTERNAL_USE_NOTICE.md). Do not publish, push, deploy or connect it to a live SIEM.

## Scope and data flow

Input is an already triaged, synthetic incident bundle. The offline pipeline performs incident/tenant-scoped retrieval → authored draft → atomic cited claims → evidence/citation review → V0 rules plus fixed-logit V2/V3 routing → unsupported-claim abstention or removal → source-only omission screening → constrained repair with fresh verification → final analyst packet. Raw log text is untrusted data. The included [positive](tests/fixtures/w8_positive_v1.json) and [negative](tests/fixtures/w8_negative_v1.json) fixtures are authored synthetic examples, not independent evaluation gold.

This RC needs no Ollama, model weights, Splunk credentials or network service after dependencies are installed. It excludes actual-model archives, private W2 evidence, rights receipts, owner attestations, model caches, `.git` history and live review records. The browser view reads only the two allowlisted synthetic cases; authenticated review writes are disabled by default.

## Clean local quick start (Windows PowerShell)

Use Python **3.14.7**. From this RC directory, place the virtual environment **outside** the RC file set:

```powershell
py -3.14 -m venv ..\egis-w8-offline-venv
& ..\egis-w8-offline-venv\Scripts\python.exe -m pip install -r .\requirements-w8-offline.txt
$env:PYTHONPATH = (Join-Path (Get-Location) 'src') + ';' + (Join-Path (Get-Location) 'scripts')
& ..\egis-w8-offline-venv\Scripts\python.exe -B scripts/w8_offline_demo.py --output experiments/w8_02_synthetic_demo_internal_rc1 --check
& ..\egis-w8-offline-venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_w8_*.py' -q
& ..\egis-w8-offline-venv\Scripts\python.exe -B scripts/w8_demo_server.py --port 8768
```

Open `http://127.0.0.1:8768/` in a local browser. Select the positive or negative case and run the pipeline. The positive report retains one cited Supported claim. The negative report removes a directly contradicted claim, abstains on an unsupported assertion and retains one source-grounded add only after fresh V3 verification. Citations refer only to evidence within each synthetic incident. The analyst packet shows evidence, warnings and review items; clicking approval without configured authentication is not a research annotation.

For a new create-only replay, choose another empty output directory and omit `--check`. Use `--check` on the new path afterward. The saved archive normalizes measured repair latency for deterministic comparison; a raw negative report byte hash may differ between valid runs.

## Integrity and limits

Run `scripts/w8_internal_rc.py --check --output .` with the same Python environment to verify the exact RC file set and SHA-256 [manifest](INTERNAL_RC_MANIFEST.json). The [acceptance report](INTERNAL_RC_ACCEPTANCE.md) records the tests, source snapshot and limitations. The [offline requirements](requirements-w8-offline.txt) pin Pydantic 2.14.1; resolved transitive versions and dependency license metadata are recorded in the acceptance report. Third-party wheels are not bundled.

All results here are **synthetic functional engineering**. The draft and NLI logits are deterministic injected adapters, not actual-model quality evidence. Historical actual Qwen/NLI diagnostics produced zero final natural claims; those archives are intentionally excluded. W2 accepted development pilots are `AI_ASSISTED_SOLO_DEVELOPMENT / NOT_GOLD`; this RC contains none of their data. Original M1/M2 and confirmatory RQ1–RQ3 are not met. Independent gold, method/calibration locks and an independently qualified OOD environment remain separate research gates. Real Splunk use requires its own authorization and custody controls.

Project source and dashboard redistribution rights have **not** been granted for public use. This package is an internal candidate under the owner's local-only decision. The source import closure includes W2 development code and a dormant public GitHub fetch URL, but the offline demo does not invoke it. Review the [internal-use notice](INTERNAL_USE_NOTICE.md) before any reuse outside this local scope.
