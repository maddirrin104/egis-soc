# W8 actual-model v6 stage diagnosis — 2026-11-21

**Scope:** Authored synthetic train fixtures only; `NOT_GOLD`. The two existing v6 archives were checked read-only. No LLM/NLI inference or archived experiment was rerun, and no threshold, rule grammar, protocol, dataset, or accepted W2 cohort was changed.

## Stage trace

| Stage | Positive v6 | Negative v6 |
| --- | --- | --- |
| Actual generation | Qwen reply, `done_reason=stop`, 52 output tokens | Qwen reply, `done_reason=stop`, 56 output tokens |
| Atomization | 3 claims; inline clause split requires review | 1 claim; strict segmentation |
| Citation scope | E-P1, E-P2, E-P3 all in fixed incident set | E-N1 in fixed incident set |
| Exact authored semantic review binding | 0/3; cited-set support `not_assessed` | 0/1; cited-set support `not_assessed` |
| Actual V2 NLI | 3 Contradicted | 1 Insufficient |
| V0 structured rules | 3 Insufficient (`RULES_UNRESOLVED`) | 1 Insufficient (`RULES_UNRESOLVED`) |
| V3 fusion | 3 Insufficient, review required | 1 Insufficient, review required |
| S2 | 3 abstained; 0 final | 1 abstained; 0 final |
| Omission and S3 | Two observable source candidates unmentioned; no repair proposal; E-P3 remains unobservable/unresolved | One observable source candidate unmentioned; one source-exact add proposed, freshly V3-verified as Insufficient (`LOW_NLI_CONFIDENCE`), then rejected as `REPAIR_NOT_SUPPORTED` |
| Final | 0 claims, explicit review/warnings | 0 claims, explicit review/warnings |

The drafts were generated and atomized; citation IDs were valid within each synthetic incident. The positive draft's temporal/elliptical wording needs semantic review, and the negative draft is also different from its authored review text. Exact authored review binding therefore did not occur. V3 was executed through the pinned NLI and structured-rule fusion path, then S2 correctly abstained. The positive actual NLI's Contradicted outputs are a model diagnostic, not evidence that the event records refute each natural claim. The synthetic V0 grammar covers structured `record/event/actor/host/time/outcome` propositions, so these natural clauses have no rule support. A new authored synthetic test shows that even an exactly reviewed, NLI-Supported natural logon claim remains V3 Insufficient when V0 cannot parse its proposition. A second actual-path regression confirms that a direct field-refuted structured claim stays Contradicted and is removed. No routing bug or silent fail-open was found.

**Status:** W5 deterministic synthetic functional MVP DONE; actual local-model path executes end to end but natural Supported retention is PARTIAL. This is an explicit grammar/review/model-quality limitation under the current uncalibrated D-032 engineering policy. The v6 cases are diagnostics, not a tuning set. A general, independently reviewed natural-to-structured proposition mapping on new train material would be needed before claiming natural-claim retention; do not add an ad hoc rule for these archived sentences or lower fusion thresholds.

## Focused verification and reproduction

- In PowerShell, set `$env:PYTHONPATH='src;scripts'` before the following commands.
- `.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w5_*.py'`: 50/50 PASS.
- `.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w8_*.py'`: 33/33 PASS, including two new actual-path regressions in `tests/test_w8_actual.py`.
- `.venv/Scripts/python.exe -B scripts/w8_actual_demo.py --output experiments/w8_02_actual_positive_v6 --check`: PASS; manifest SHA-256 `d419044fe208af8b5751fd2f6e50d3be990e78ebda4309233bc2fa2c79b66953`.
- Same check with `experiments/w8_02_actual_negative_v6`: PASS; manifest SHA-256 `928f28fbb90c7b2a03b13223a63705ba9f6b935f5bcb64890f99c6d7e7a09c9a`.
- `.venv/Scripts/python.exe -B scripts/w8_offline_demo.py --check`: positive/negative deterministic v11 archive PASS. `.venv/Scripts/python.exe -B scripts/w5_synthetic_qa.py --model qwen3.5:4b-q4_K_M --digest d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04 --check`: W5-08 v2, 9/9 stages PASS. These are integrity replays, not new inference.
- The archived positive/negative `generation/`, `diagnostics.json`, `report.json`, and `manifest.json` preserve input/output, config/model identity, evidence and stage traces. Checks are byte/integrity verification, not a new model run or confirmatory evaluation.

## W6–W8 completion matrix

| Task ID | Current status | Implementation and tests/artifacts | Missing deliverable | Dependency | Authorized next engineering? |
| --- | --- | --- | --- | --- | --- |
| W6-A / RQ3 B | PARTIAL / BLOCKED | `w6_environment_b.py`, metadata tests | Actual independent B qualification and OOD evaluation | Custodian rights, operator/lineage/overlap audit, gold, W7 lock | Metadata tooling yes; B scoring no |
| W6-B R1–R6 | DONE synthetic / scoring blocked | `w6_robustness.py`, focused synthetic tests | Human-reviewed R5/R6 labels and real robustness table | Eligible population and review | Synthetic hardening yes; scoring no |
| W6-C profiling | PARTIAL | `w6_profiling.py`, synthetic v3 archive/check | Full actual-model cold/warm profile, tokens/cost under authorized workload | Exact model runtime, workload, pricing if cost claimed | Yes, synthetic/development only |
| W7-A/B metrics and bootstrap | DONE tooling / research blocked | `w7/metrics.py`, `w7/bootstrap.py`, v8 synthetic archive | Frozen eligible RQ1–RQ3 tables | Independent gold, lineage, method and access lock | Synthetic tooling yes; confirmatory no |
| W7-C calibration | PARTIAL | `w7/calibration.py`, adverse scenario catalog/tests | Approved grid and official 1,000×10,000 pre-test runs | Method/grid lock and compute gate | Tiny synthetic smoke yes; official run gated |
| W7-D/E ablation, agreement, readiness | PARTIAL research | `w7/ablation.py`, `w7/agreement.py`, `w7/readiness.py` | Real ablation/agreement and admitted evaluation | Eligible labels, independent reviewers, access | Tooling yes; real scoring no |
| W8-A/B end-to-end demo | DONE synthetic | `w8_demo.py`, two authored fixtures, W8 v11 archive; focused W8 33/33 | Actual natural Supported retention | General evidence-backed proposition handling and review | Yes, new synthetic train only |
| W8 actual local adapters | PARTIAL quality | `w8_actual.py`, positive/negative v6 archives, actual V2/V3 traces, this diagnosis | Validated natural-claim retention, clean release evidence | New train validation; D-032 review before real use | Yes, synthetic engineering only |
| W8-C/D local review | DONE synthetic single-owner / release partial | `w8_api.py`, review store/UI and tests | Production security and real analyst study | Separate authorization and operating controls | Synthetic maintenance yes |
| W8-E Splunk | PARTIAL | `w8_splunk.py`, fake-transport tests | Live read-only integration | Connection, rights/privacy approval | Fake transport yes; live no |
| W8-F/G report and reproducibility | DONE skeleton/offline / final blocked | Paper skeleton, README, model cards, W8 archives/checks | Confirmatory results, clean public-safe release | RQ1–RQ3 gates, publication approval | Offline packaging yes; final claim no |

**Next authorized task:** On new authored synthetic train material, design and test a general natural-language proposition extraction/binding path with exact evidence scope and human semantic review, preserving V2/V3 parity and current abstention. Keep it independent of v6 outcome tuning. W6-C actual-model profiling is the next independent P1 engineering task if that mapping remains blocked. Confirmatory RQ1–RQ3, real PDS-01 V0/V3, independent B and live Splunk remain gated.
