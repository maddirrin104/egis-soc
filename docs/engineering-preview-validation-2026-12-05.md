# Final engineering validation — 05/12/2026

**ENGINEERING PREVIEW — NOT OPERATIONALLY ACCEPTED.** Owner cho phép V6 Structured
provisional demo, không final model selection. Native export/qualification/acquisition
loops và formal evaluation không đủ điều kiện được DEFERRED/HOLD; không hỏi SSH.
BOTSV3-ANALYST-STUDY-v1 không áp dụng, protocol/gold/splits/V5/V6 không đổi.

## 1. Actual full regression

| Execution | Collected/executed | Passed | Failed/errors | Skipped | Expected failure/unexpected success |
|---|---:|---:|---:|---:|---:|
| Full baseline trước additive preview | 884/884 | 884 | 0/0 | 0 | 0/0 |
| Full current sau import/API/UI bổ sung | 893/893 | 893 | 0/0 | 0 | 0/0 |
| **Final full current sau UI upload-cap fix** | **893/893** | **893** | **0/0** | **0** | **0/0** |

Final suite chạy **122,1974s**. Đây là full discovery hiện tại, không cộng historical
853 với test counts từ các sessions. Initial runner invocation có lỗi discovery vì
explicit top-level trên non-package tests directory; đã sửa private runner và chạy
full discovery thành công. Không che failure đó hoặc gọi failed invocation là test run PASS.

Exact private runner: `engineering-closure-20261205-01/run_full_tests.py`,
`unittest.defaultTestLoader.discover('tests', pattern='test*.py')` + standard
TextTestRunner; logs/structured counts dưới cùng private output. Final log
`release-final-full.log`, metrics `release-final-full.json`.
Environment `PYTHONPATH=.;src;scripts;tests`, bytecode disabled, HF/Transformers offline.
Acquisition-like 42-byte stdout trong suite là mocked synthetic transport test,
không actual dataset acquisition. Model/security negative tests dùng explicit doubles
khi ghi rõ; full regression không được gọi là 893 empirical model evaluations.

## 2. Implementation audit — 16 components

| Component / acceptance for preview | Actual implementation/evidence | Status / remaining boundary |
|---|---|---|
| Incident ingestion | [canonical ingestion](../src/egis_soc/canonical_ingestion.py), [new JSON contract](../src/egis_soc/engineering_preview.py) | Existing canonical components; new UI entry only declared normalized synthetic. No real-source auto-admission. |
| Canonical normalization | [source XML normalizer](../src/egis_soc/dataset_v2.py), schema/provider/time/hash tests | Component tests PASS; no new raw live-SIEM-to-report validation. |
| Incident-scoped retrieval | [BM25](../src/egis_soc/development_retrieval.py), [scope contract](../src/egis_soc/development/contract.py) | Incident/tenant checked before resolution/ranking; no global cross-source retrieval. |
| Actual Qwen generation | [frozen runtime](../src/egis_soc/operational_runtime.py) | New3 actual calls, exact digest, bounded prompt/schema, no mock fallback. |
| Natural Claim Adapter v2 | [adapter](../src/egis_soc/pds01/natural_claim_adapter_v2.py) | Frozen extraction/compound diagnostics; no automatic human atomicity certification. |
| V6 Hybrid Verification | [candidate](../src/egis_soc/pds01/development_candidate_v6.py), [integration](../src/egis_soc/offline_v6.py) | New15 actual ModernBERT calls; frozen rules/fusion unchanged. |
| Critical-fact inventory | `source_inventory` in offline integration | Source-only operational observations, NOT independently annotated critical facts. |
| Omission detection | [priority](../src/egis_soc/pds01/omission_repair_v2.py) | Same scoped evidence; unresolved coverage retained for review. |
| Controlled repair | Frozen integration, budget≤2 | New6 repairs attempted; no recursive/unbounded new model loop. |
| Re-verification | `assess` used for every repair | New6/6 reverified and retained in authored synthetic runs. |
| Citations | Generated IDs subset of retrieval; incident/tenant resolve | Validity separated from support; foreign/duplicate/missing references fail closed. |
| Analyst review | [auth](../src/egis_soc/w8_auth.py), frozen version/hash-bound review API | Auth/session/logout/stale binding tests PASS. Actual owner actions remain Pending, not fabricated. |
| FastAPI | [additive preview](../api/engineering_preview.py), frozen report/review endpoints | Actual HTTP3runs + negative boundary checks; no live index or filesystem path import. |
| Streamlit | [preview UI](../dashboard/engineering_preview.py) | AppTest + browser saved-report/evidence inspection; literal text, upload cap, no automatic approval. |
| JSON import/export | Synthetic contract + input/report/assessment archive | ≤32KiB/3events, raw SHA/UTC/scope/provider/gold checks; real/HOLD data rejected. |
| Audit/reproducibility | Immutable report/input hashes, create-only runs, versioned assessments, package manifests | API append-only, NOT tamperproof against storage owner; no independent custody assertion. |

Reproducible integration gaps fixed additively: missing JSON UI/CLI entry, PDS custody
dependency on the old synthetic API route, missing saved-run reopen/export-of-assessments,
and Streamlit's default200MB upload transport allowance. Current transport cap1MiB plus
strict32KiB model-input cap. Frozen runtime/candidate files not edited; no new model version.

## 3. Security validation report

| Check | Actual executed evidence | Verdict and limit |
|---|---|---|
| Cross-incident / cross-tenant | Full contract/store/retrieval tests; new import foreign IDs/tenant tests | PASS deterministic boundaries, not live tenant isolation certification. |
| Invalid citations/missing evidence | Full verifier/pipeline tests, foreign/duplicate/empty-ID rejection | PASS; citation validity never used as gold support. |
| Unsupported claims | Synthetic negative verifier tests + actual reports retaining only predicted supported | PASS routing/recheck mechanics; semantic quality requires human references. |
| Compound processing | Full adapter/operational tests; extraction trace retained | PASS tested finite grammar; arbitrary atomicity unresolved/reviewed, no parent-label inheritance. |
| Malformed/oversize/label-bearing JSON | Strict duplicate-key/nonfinite/hash/provider/UTC/gold/schema tests | PASS; no input values echoed in new validation errors. |
| Prompt injection | Existing untrusted-content prompt/claim/citation/parser tests, literal UI test | PASS tested controls only; NOT empirical immunity to all hostile prompts. LLM never executes telemetry. |
| Host/Origin / CSRF-style boundary | Actual HTTP403 for evil Host and Origin | PASS loopback/same-origin checks; not a multi-user network service. |
| HOLD/real source bypass | Actual HTTP400/422; unit source-path/schema tests | PASS; BOTSv3/SOCBED cannot enter preview by source name. |
| Resource/input/repair limits | Full config/token/claim/repair tests; actual contention409 | PASS configured guards; not OS memory sandbox/hard global wall-time enforcement. |
| Timeout/backend failures | Full generation timeout/digest/failure tests and new API exception suppression | PASS deterministic doubles; no deliberate kill/restart of actual backend. |
| Analyst auth/version/logout | Scrypt/session binding, stale409, after-logout401 in focused/full tests | PASS synthetic test identity only; no real owner signoff recorded. |
| API archive corruption | Input/report digest and linked-path rejection tests | PASS tested drift cases; filesystem owner can edit storage/pins. |
| UI/input-output | AppTest literal `<script>` text + actual browser claims/evidence; JSON export | PASS tested paths; browser review mutation disabled by default. |
| Sensitive-data exposure | Private outputs; generic422/503 negative tests; source-only/synthetic package allowlist | No raw private dataset/credential/gold intentionally packaged; not a formal secret-scanner/privacy certification. |
| Backend network posture | Existing Ollama listener `::`:11434 observed | **NOT HARDENED** for homelab; client loopback is not proof server is loopback-only. No service/firewall changes made. |

Actual HTTP negative checks: rebinding403, cross-origin403, HOLD source400, real bundle422,
invalid source path400; concurrent inference409. None initiated extra model calls.
Reviewer identity mutations demonstrated only with SYNTHETIC-TEST-NOT-HUMAN in disposable
tests; actual first12/S12-01 and all64 human fields remain unchanged.

## 4. Actual runtime and resource profiling

Three new actual HTTP runs from **extracted preview**, same exact synthetic incident,
same Structured config, input/evidence, prompt/digests and candidate; no quality tuning.
Initial `/api/ps` reported0 resident Ollama models. API startup2,8292s; UI startup3,3044s.
OS/file-cache coldness not controlled. API first-inference cold is not a fresh OS boot.

| Run / condition | HTTP wall s | Qwen stage s | Model load/integrity s | Verification s | Repair/reverify s | Peak sampled RSS bytes |
|---|---:|---:|---:|---:|---:|---:|
| New API worker, first inference | 48.7383 | 22.4380 | 24.7946 | 0.8352 | 0.4230 | 5481586688 |
| Same worker, cache-warm/reloaded models | 25.6848 | 19.4706 | 4.9477 | 0.6213 | 0.4488 | 5866987520 |
| Same worker, cache-warm/reloaded models | 22.4803 | 16.6064 | 4.5925 | 0.6356 | 0.4315 | 5868990464 |

Retrieval0,00014–0,00044s; source inventory/omission priority separately archived.
Each run Qwen244 input +128 output tokens,3 draft claims,S2 retains1,S3 has3,
2/2 repairs reverified. Total **3 Qwen +15 ModernBERT**, **6/6 repairs**,0 actual
inference failures/timeouts. NLI `latency_ns` per call retained in archived report;
verification/repair columns include rules/adaptation and are not pure NLI forward time.
Recorded NLI backend-call latency sums (5calls/run): **1,232288 / 1,0638893 /
1,0609774s**; includes backend preprocessing, not isolated accelerator kernel time.
Qwen column is generator-stage wall including transport/checks, not isolated GPU kernel time.

50ms samples cover controller, its owned API/UI server process trees and existing
Ollama trees, PIDs deduplicated. UI initially idle; browser opened after profiling.
**5.869GB decimal / ~5.466GiB peak summed RSS**, not unique physical deployment RAM;
shared pages may be double-counted, browser/OS/VM/VRAM excluded, polling errors recorded.
Host has33.460GB physical memory; this is not an8GB target-machine experiment.

Fully resident-warm **NOT MEASURED**: frozen Qwen request uses keep_alive0 and API does
not explicitly retain an NLI instance across calls. No frozen configuration changed
to manufacture that condition. **p95 NOT ESTIMATED** from three observations.

| Original target topology | Actual status |
|---|---|
|4GB: retrieval/verifier, LLM outside VM|NOT MEASURED; current combined4B demo is not this topology.|
|8GB: smaller Qwen/sequential components|NOT MEASURED on8GB machine; no guarantee from current-host RSS.|
|12GB: trial4B plus lean services|NOT MEASURED on12GB machine; current sampled bound is descriptive only.|

## 5. Release/installation evidence

Versioned preview extends existing335-file source-only RC without modifying its ZIP
or pins. New config is Structured opt-in; selected_final_model stays null.
Synthetic input and actual synthetic example report included; no model weights,
raw private telemetry, human annotations, credentials or reserved gold included.
Exact ZIP SHA-256/content count is recorded in external preview manifest/final receipt,
not a circular self-hash inside the ZIP.

Final deliverable revision **02**: **349 files / 974.378 bytes**, SHA-256
`0382d9e5ee1926eb7e4a7606851866756106d9758eb260d03aacd5e16a43ecbc`.
Fresh ZIP extraction/content hashes PASS; **104 packaged-subset tests PASS**.
Initial revision01 full packaged discovery had3 missing-helper import errors in59
tests; exact authored synthetic helper was added, original ZIP/logs preserved,02
retested. This was a packaging gap, not a model change or hidden test exclusion.

One additional actual **CLI** run from the final fresh extraction passed in
**55,3446s pipeline elapsed** (CLI process startup/import không nằm trong số này)
to verify the new CLI/archive integration. It is separate from the
three HTTP resource-profile observations, not a fourth latency sample for that
experiment. New session actual totals: **4 Qwen +20 ModernBERT**,8/8 repairs
reverified; no human references or quality scores created. Historical first3 runs
remain separate artifacts; none were overwritten or counted as new observations.

Actual3model runs and browser reopened saved report from extracted root using existing
environment. A brand-new venv was also created: import failed with missing FastAPI;
no offline wheelhouse supplied/usable pip wheel cache, no network dependency download.
**Clean-install proof BLOCKED**, not portable. [Installation/reproduction guide](engineering-preview-installation-2026-12-05.md)
records existing cache/archive prerequisites, exact model identities and offline commands.

## 6. Six separate readiness decisions and acceptance backlog

| State | Verdict | Minimum remaining condition |
|---|---|---|
|Engineering completion|VERIFIED scoped synthetic offline implementation|General real-source ingestion/operations remain separate future integrations.|
|Offline prototype readiness|READY on tested same-host existing environment|Clean offline wheelhouse/install, other machine/runtime portability not verified.|
|Research report completion|COMPLETE DRAFT with evidence/limitations|Owner/academic review, not a claim all hypotheses succeeded.|
|Scientific completion|DEFERRED / INCOMPLETE|Qualified unused lineages, genuine source-first/atomic gold, independent annotation, method/calibration/statistical gates.|
|Operational acceptance|NOT ACCEPTED|Final selection/freeze, disjoint acceptance population, security/resource/deployment qualification and genuine owner decision.|
|Homelab pilot readiness|PLAN/CONTRACT READY, NOT CONNECTED|Owner-reviewed read-only TLS/index identity/network hardening and prospective lineage/collection plan before actual pilot.|

First12+S12-01 remain genuine-review backlog, not another UI build task. SOCBED/BOTSv3
remain HOLD; native export and further acquisition DEFERRED by current user. No source
loops, reserved data, training or V7. Provisional demo permission is NOT final scientific
model selection or operational promotion.

## 7. Deliverable map

- Validation/security/resource reports: this report + private full logs/profile JSON.
- Engineering preview release + synthetic demo + actual example: versioned ZIP/private content manifest.
- [Installation/reproduction](engineering-preview-installation-2026-12-05.md).
- [Completed research draft](final-research-report-2026-12-05.md).
- [W1–W8/M1–M4 closure and backlog](project-closure-checklist-2026-12-05.md).
- [Homelab read-only preparation and prospective collection contract](pre-homelab-pilot-and-collection-2026-12-05.md).

Private evidence root: `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/engineering-closure-20261205-01`.
Final source/context/package preservation checks and precise inventory are saved after
the final documentation/package write; no unexecuted check is implied by this mapping.
