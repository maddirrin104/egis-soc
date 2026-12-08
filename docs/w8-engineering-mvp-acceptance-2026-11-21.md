# EGIS-SOC engineering MVP acceptance checklist — 2026-11-21

**Decision:** `ENGINEERING_COMPLETE` for the **offline synthetic vertical slice and exploratory package**. The broader **actual-model quality milestone is PARTIAL**: the fresh actual Qwen/NLI natural train run executed and retained zero final claims. `RESEARCH_COMPLETE = NO`. This checklist is an engineering record, not owner approval, research gold, or a public release authorization.

**Earlier public-release preflight:** [Clean-environment reproduction](w8-release-preflight-2026-11-21.md) PASS on an exact 67-file source snapshot with a new Python 3.14.7 venv, Pydantic 2.14.1 install, W8 v14 hash/replay check, 15/15 offline smoke tests and matching stable positive/negative replay hashes. Public-release audit **FAIL / unresolved** because project code/dashboard redistribution rights are undocumented and ten README links were missing from that minimal snapshot. No public RC was created. This finding does not retract the narrower offline synthetic engineering result above.

**Final internal RC closeout:** After the owner's explicit **local-only Internal RC** decision, a [74-file Internal RC](../../egis-w8-internal-rc1/) with self-contained README, local-use notice, new source-pinned demo archive and [sealed manifest](../../egis-w8-internal-rc1/INTERNAL_RC_MANIFEST.json) SHA-256 `fd09f706e6c2223d83dd9b3defeed0525fb8f28358c4f27218a05bd61f11e5ae` passed exact file/hash/link checks, clean-room W8 **15/15**, and stable offline replay. **Engineering MVP COMPLETE; Internal RC READY; Public release BLOCKED; Research completion BLOCKED.** The [closeout report](w8-internal-rc-closeout-2026-11-21.md) preserves the ten-link classification and validation evidence. The earlier public-release preflight status remains historical, not a description of this internal RC.

## Data flow and integrity

The implemented synthetic path is already triaged incident evidence → incident/tenant-scoped structured/BM25 retrieval → local or authored draft → atomic cited candidates → S1 citation audit → matched V2/V0/V3 verification and S2 fork → source-only omission screen → constrained S3 proposal and fresh V3 re-verification → final report/analyst review. The new W8 path maps only one fully specified natural logon form (record, event, actor, host, time, outcome) to the existing V0 field checker. V2 still receives the original natural text and V3 compares the same request; the source text and final natural text remain unchanged. Anything outside this closed grammar, without a valid single same-incident citation or without complete matching fields, abstains or is refuted. A valid citation ID alone never establishes semantic support.

## Verified artifacts

| Artifact | Manifest SHA-256 | Verification and boundary |
| --- | --- | --- |
| [W4-05 synthetic matched archive](../experiments/w4_05_synthetic_matched_v1/) | `809fd7239a7f7d77f97cf1478ddd4ae32f3565a3066727b6e0f8e856d55638e3` | Ten authored synthetic train pairs; pinned score replay, no new NLI inference |
| [W6 synthetic engineering archive](../experiments/w6_synthetic_engineering_v3/) | Source-pinned by package v3 | R1–R6 framework and non-model stage profiling; R5/R6 review pending |
| [W7 synthetic infrastructure archive](../experiments/w7_00_synthetic_infra_v8/) | Source-pinned by package v3 | Metrics/statistics candidate infrastructure; official calibration not run |
| [W8 offline positive/negative v14](../experiments/w8_02_synthetic_demo_v14/) | `9c6aff878eaf9b4aa0f3eed9be3244b2c8774354a6fd0fd35e2196de092e70c5` | Two runnable deterministic cases, check PASS |
| [W8 natural train v1](../experiments/w8_natural_train_v1/) | `099549edb32f8e0a67e39205387656b0f5a2198dd90331ebaa36a5dcd0255512` | One cited natural claim retained; `INJECTED_TEST_BACKENDS`, `NOT_GOLD` |
| [W8 natural actual v1](../experiments/w8_natural_actual_v1/) | `0db282a7fa27f7ef7cf4761040f6e934f3d8dee511e0a39299771c80a4b5966e` | Actual Qwen/pinned NLI, one cited draft, zero final; archive check PASS |
| [Exploratory engineering package v3](../experiments/w8_engineering_package_v3/) | `b77aa41a2f967390ff152b21df954842ac8bee178feb77a8c315a31b3bbc05fe` | Source/code/output hash checks, generated `evaluation.json` and `report.md`; actual negative result preserved |

The historical actual-model positive/negative v6 archives remain immutable diagnostics. Their old source pins are version-specific; current-code archive checks are expected to reject them after the W8 source revision. No v6 file was regenerated or overwritten.

## Acceptance gates

| Gate | Status | Evidence / limitation |
| --- | --- | --- |
| End-to-end offline demo and analyst packet | PASS synthetic | v14 positive retains one supported source-exact claim; negative removes contradiction, abstains on unsupported claim and retains one source add only after re-verification. Existing local API/review tests pass. |
| New natural positive and safety cases | PASS synthetic | New train fixture has no authored support answer. One natural claim survives exact field, citation and V3 checks. Contradiction, negation, ambiguity, unsupported content, mismatched fields, missing outcome, foreign citation and tenant mismatch fail closed. |
| Actual local-model natural retention | PASS execution / PARTIAL quality | [Actual v1](../experiments/w8_natural_actual_v1/) generated 1 cited natural claim; V2 Supported, V0/V3 Insufficient, S2 abstain, 0 final. Its wording omitted record ID and timestamp required by the strict mapping. Historical v6 3/1 drafts and 0/0 final remain unchanged. |
| Focused and full offline tests | PASS | W5 50/50; W6 6/6; W7 18/18; W8 41/41, each exit 0. Final full offline unittest **564/564 PASS**, exit 0, after all source/test changes. |
| Reproducible archive/check | PASS current worktree | W8 v14, natural injected v1, natural actual v1 and package v3 checks pass; tamper tests pass. Source manifests and exact output hashes are bound. Clean machine reinstall remains NOT RUN. |
| Exploratory results | PASS descriptive only | [Generated tables](../experiments/w8_engineering_package_v3/report.md) include per-class S/C/I, confusion, Macro-F1, W6 latency/RSS, W7 ablation and W8 citation/action/repair counts plus the actual zero-final trace. V3 has five synthetic Supported→Insufficient outcomes; negative results retained. Independent semantic citation accuracy and W8 CFR/UCR/CSA are N/A with reasons. |
| Public-safe documentation and links | PASS static review | [README](../README.md) includes clean-environment commands and scope; its 14 relative Markdown links resolve, as do 15 links in this checklist and 8 in the paper skeleton. A targeted scan of package v3 and injected/actual natural archives found no machine-absolute path, authentication token, private backup path or API key pattern. No publication or staged-file review occurred. |
| Real Splunk / B / confirmatory RQ1–RQ3 | BLOCKED | Live connection needs separate authorization. B rights/lineage/overlap/independent review, independent gold, D-032/method lock, official W7 calibration and held-out access remain unmet. |

## Reproduce read-only checks

From the repository root in PowerShell, set `$env:PYTHONPATH='src;scripts'`, then run:

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_w5_*.py' -q
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_w6_*.py' -q
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_w7_*.py' -q
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_w8_*.py' -q
& .\.venv\Scripts\python.exe -B scripts/w8_offline_demo.py --output experiments/w8_02_synthetic_demo_v14 --check
& .\.venv\Scripts\python.exe -B scripts/w8_natural_train_demo.py --check
& .\.venv\Scripts\python.exe -B scripts/w8_actual_demo.py --output experiments/w8_natural_actual_v1 --check
& .\.venv\Scripts\python.exe -B scripts/w8_engineering_package.py --check
```

The [README](../README.md), [architecture](architecture-v1.md), [research protocol](research-protocol.md), [annotation guidelines](annotation-guidelines.md), [paper skeleton](w8-01-paper-skeleton-2026-11-15.md) and this checklist provide the runnable demo, method boundaries, exploratory results and limitations. No protected research artifact or final metric definition was changed.

## W2 preservation check

Read-only replay of all 81 owner event files verified consecutive sequence, previous-hash links, filename SHA-256 and checkpoint head `7aec902aafa1546b7ef75a280b5cbd690a52f62eec5c9785737959e1a01faa02`. The actual checkpoint is **10/10 source decisions, 20/20 reviewed fixed facts and 50/50 labeled pairs**; completed response and rights receipt exist. The protected acceptance report SHA-256 `496289b2203d9162a93fc2c49ec7f5bd3f74335d38e7b2c5e5a99ee38f453ec9` records 10 accepted **development-only** pilots and original M1 0/10. The sequence-16 checkpoint was historical. No W2 annotation, finalization or runner was repeated.

## Remaining work, in priority order

- **P0:** Verify the documented offline commands in a clean environment before calling the broader engineering release reproducible. The actual `natural` v1 diagnostic has already run and remains zero-final; do not tune grammar or thresholds against this case or historical v6.
- **P1:** Profile a permitted full model/pipeline workload with true cold/warm labeling, model tokens and optional cost; retain R5/R6 human review as pending. Complete public-safe staged-file allowlist and dependency reinstall before any release request.
- **P2:** Optional UI polish only if analyst demo inspection finds a concrete usability defect.
- **Research gates, separate:** independent gold and lineage, original M1, separately authorized real PDS-01 V0/V3, independent B, D-032/method lock, W7 official calibration and held-out access. No confirmatory RQ1–RQ3 claim until each applicable gate passes.
