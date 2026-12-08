# D-043 — exact reproduction and owner-review commands

Run from the repository in ordinary owner PowerShell, using the existing private accepted PDS roots. These commands **check saved development outputs**, not final research evaluation or fresh inference. No live SIEM or network is used.

```powershell
Set-Location -LiteralPath 'D:/ml-for-cs/project'
$env:PYTHONPATH='src;scripts;tests'
$py='D:/ml-for-cs/project/.venv/Scripts/python.exe'
$private='D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
& $py -B scripts/check_engineering_release.py
if ($LASTEXITCODE -ne 0) { throw 'Release pins failed' }
& $py -B scripts/d043_exploratory_figures.py --output docs/figures/d043-20261203 --check
if ($LASTEXITCODE -ne 0) { throw 'Figure pins failed' }
& $py -B scripts/remediation_actual_v3.py --output "$private/remediation-S05-v3-d043-20261203-01" --check
if ($LASTEXITCODE -ne 0) { throw 'Actual S05 archive failed' }
& $py -B scripts/remediation_actual_v3.py --output "$private/remediation-S08-v3-d043-profile-20261203-01" --check
if ($LASTEXITCODE -ne 0) { throw 'Actual S08 archive failed' }
& $py -B scripts/final_claim_review.py --output "$private/final-review-S05-d043-20261203-01" --check
if ($LASTEXITCODE -ne 0) { throw 'S05 source view failed' }
Start-Process -FilePath "$private/final-review-S05-d043-20261203-01/review.html"
```

The private HTML is a read-only view of actual-model output, scoped citations and repairs; it does not authenticate an analyst approval. The synthetic FastAPI/Streamlit fallback and its separate optional review store remain documented in the [existing UI instructions](w8-fastapi-streamlit-demo-2026-12-02.md). No UI extension is necessary. S05/S08 are demonstrations, not extra independent RQ2 incidents and not replacements for the saved ten-run population.

## Optional new semantic judgments — not a repeat of the old 70

The [review packet](datasets/d043-owner-semantic-review-packet-2026-12-03.md) explains whole-claim support, citation semantic support and S2/S3 fact coverage. Keep the immutable blank packet unchanged. Make separate private completed copies, using a new directory name if this one exists:

```powershell
$blank=Join-Path $private 'd043-owner-semantic-review-20261203-01'
$completed=Join-Path $private 'd043-owner-completed-01'
New-Item -ItemType Directory -Path $completed -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath "$blank/claim-review.tsv" -Destination "$completed/claim-review.tsv" -ErrorAction Stop
Copy-Item -LiteralPath "$blank/fact-coverage.tsv" -Destination "$completed/fact-coverage.tsv" -ErrorAction Stop
```

Fill only the `owner_*`, reviewer and actual UTC columns in those copies. Do not edit identities/text/evidence, drop rows or turn machine matches into human judgments. Labels are exactly `supported`, `contradicted`, `insufficient`; citation/coverage answers exactly `yes`, `no`, `uncertain`. For citation `yes`, the combined cited evidence must support the whole claim **and every citation must be scoped and materially relevant** (unchanged annotation P-04); an extraneous/wrong citation is not Yes. Coverage Yes requires faithful complete meaning-bearing attributes, not partial mention (P-05). Dates use real UTC ending `Z`. Adverse/uncertain answers need notes. One recorded owner is not independent gold, and this checker does not authenticate reviewer identity.

After review:

```powershell
& $py -B scripts/d043_review_metrics.py --dataset-root D:/ml-for-cs/egis-w2-backup/pds01 --claims "$completed/claim-review.tsv" --coverage "$completed/fact-coverage.tsv" --output "$completed/metrics-01.json"
$reviewExit=$LASTEXITCODE
if ($reviewExit -eq 2) { Write-Output 'Review incomplete/uncertain or invalid input: inspect status/NA reasons; no completed metric claim.' }
elseif ($reviewExit -ne 0) { throw 'Review checker failed' }
```

Output is private, create-only and hash-binds inputs, template, source aggregate and runner. Exit 0 means complete **descriptive** review, not independent gold/final evaluation; exit 2 means blocked or invalid. Omit `--output` for read-only inspection. Reuse neither an existing output filename nor the original blank directory for output. Per-metric gates are independent: complete coverage can permit CFR while UCR/CSA remain NA. Uncertain coverage/support is not silently counted as No. Fixed denominators are 19 eligible facts per stage, 30 S2 factual/cited claims, 50 S3 factual/cited claims. UCR counts Contradicted+Insufficient; CSA requires full cited-set support, not ID validity. No CI or non-inferiority test runs.

For the original research route, the [W7 contract](execution-checkpoint-2026-12-03-critical-path.md#runner-inventory-and-execution-boundary) lists missing source/gold/B/method/calibration/custodian gates. There is **no final sealed RQ1–RQ3 CLI yet**; development and synthetic commands must not be advertised as final evaluation. Implement/test that adapter once its method and protected input binding are approved, then record its exact CLI before unsealing.
