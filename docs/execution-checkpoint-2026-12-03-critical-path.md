# Critical-path execution checkpoint — 2026-12-03

## Scope and observed state

Task: resolve or reduce W2 source/custody blockers, choose the shortest valid dataset route, evaluate proposed D-043 B, and prepare W7 execution gates. Affected files: this checkpoint, [owner packet](datasets/critical-path-owner-decision-packet-2026-12-03.md), `docs/context/{CURRENT_STATE,TASK_BOARD,HANDOFF,DECISION_LOG,INDEX}.md`. Validation: read-only preparation/W7/release checks, context check and `git diff --check`. Forbidden surfaces: raw logs, sealed gold/test/OOD, split IDs, metrics/denominators, thresholds, protocol/config, original custody files and historical archives. No acquisition, normalization, source admission, model inference, final evaluation or new owner approval occurred in this session.

Git at start: branch `main`, HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`, mixed pre-existing tracked/untracked changes; no staging, reset, checkout, commit or merge. Existing uncommitted work was retained.

The [short owner packet](datasets/critical-path-owner-decision-packet-2026-12-03.md) gives choices, recommended decisions, exact owner diagnostic and what each decision unblocks. It points to existing full D-036/D-026 procedures; no audit is repeated. D-025-A1 and D-043 remain proposed. D-045 is a new **proposal only** for prospective D-026 custody-gap handling; historical gaps remain documented.

### Same-day critical-path clarification

The first owner decision is D-043 A/B. For **B's existing ten-scenario minimum**, source expansion, D-025-A1/D-045 recovery, O5 admission, qualified B, independent gold and final W7 are separate future tasks. Existing PDS development admission, 50 original-prose pairs, ten S0–S3 attempts and D-041 pins supply the bounded descriptive population. After explicit B approval, apply the proposed controlled addendum, retain the negative RQ1 and RQ2 execution findings, mark semantic CFR/UCR/CSA `NA` until new owner item-level judgments, and state RQ3 `NOT RUN` without a comparable admitted external source. This is a feasible personal-capstone route subject to institutional acceptance; it does not complete M1–M4 or confirmatory RQ1–RQ3. [Reordered owner packet](datasets/critical-path-owner-decision-packet-2026-12-03.md) is the decision artifact. No approval, new source, experiment, custody write or final-run access arose from this clarification.

This same-day follow-up changed only the owner packet, this checkpoint and context/handoff entries; it rechecked the D-043 and owner-packet hashes and Git state. The previous preparation/W7/release PASS and 645-test result below are inherited, not rerun. Controlled protocol/config, raw/custody, sealed gold/test/OOD, split IDs, metrics, denominators, thresholds and historical archives remain untouched.

## Runner inventory and execution boundary

| Existing runner/engine | Verified role | Missing for final research |
|---|---|---|
| `scripts/pds01_frozen_v3_evaluation.py`, `scripts/pds01_development_experiment.py` | Actual-model V0/V1/V2/V3 **development** on original PDS prose; full50 saved, V3/V2 matched, negative result | Gold-independent held-out A/B inputs, method approval and real sealed runner; V1 resubstitution cannot be treated as held-out baseline |
| `scripts/remediation_actual_v3.py`, `scripts/pds01_accelerated_summary.py` | Ten actual-model development S0–S3 archives, S2/S3 fork checks and descriptive counts | Semantic emitted-claim and fact coverage judgments; protected sealed incident loader and final S2/S3 execution |
| `src/egis_soc/w7/{metrics,bootstrap,count_cache,calibration,agreement,readiness}.py`, `scripts/w7_synthetic_infra.py` | Synthetic metric arithmetic, component bootstrap, toy calibration, agreement/readiness scaffolds | Approved real-data adapter, final metric/NA binding, calibrated pre-test scenario grid, authenticated gate, sealed final runner |
| `scripts/dataset_fasttrack_prepare.py` | Hash-bound preparation inventory, lineage/split **proposals**, blank annotation templates and B screen | Actual source/lineage evidence, independent review, split approval and seal |

No executable final RQ1–RQ3 command currently exists. `check_readiness` intentionally returns `heldout_execution_authorized=false` even with caller-supplied PASS references. A command advertised as final now would bypass missing human authentication and unapproved D-032/D-042. Implement the sealed runner only after the approved method/input binding below; then run it once under custodian authorization, create-only, without tuning from output.

### Read-only commands executable now

In repository PowerShell with configured `.venv`, these commands check technical artifacts only:

```powershell
$env:PYTHONPATH='src;scripts;tests'
.\.venv\Scripts\python.exe -B scripts/dataset_fasttrack_prepare.py --output experiments/dataset_fasttrack_20261202 --check
.\.venv\Scripts\python.exe -B scripts/w7_synthetic_infra.py --check
.\.venv\Scripts\python.exe -B scripts/check_engineering_release.py
```

Observed this session: preparation 9 artifacts `PASS`/`NOT_GOLD`, W7 v8 archive integrity `PASS`, engineering release 158 pins `PASS`, all native exit 0. Full 645/645 offline regression and W8 archive replay are inherited from the preceding checkpoint, **not rerun here**. No Python source changed; targeted checks are sufficient for this documentation/proposal session.

### Required input contract before an authenticated final runner is implemented

1. **Source/custody package:** owner-signed, hash-bound source-specific rights/privacy/use, actual operator/run/template/collection provenance, exact incident/tenant/member/record boundaries, original raw hashes and independently retained custody heads. `UNKNOWN` run is development only. Cross-source D-026/PDS overlap and O5/OTRF ancestry must be dispositioned. Acquisition and a valid ZIP alone are insufficient.
2. **Research population:** source-first independently annotated supported observable critical facts; arm-independent draft-derived primary S/C/I pairs with citations; initial independent rater decisions, disagreements/adjudication, label version and supporting evidence IDs; generator outputs cannot define gold. Exact counts and class availability must be observed before locking, not inferred from 50 PDS development pairs.
3. **Protected split:** incident/family/run/template/collection graph, near-duplicate audit, one immutable component per dependency group, unused A test and independently collected B, source reservation, signed split manifest/hash and sealed gold. PDS01_ALL and already exposed AIT data cannot become untouched held-out material.
4. **Method/statistics:** versioned D-032/D-042 adoption, exact NLI checkpoint/tokenizer/label order, prompts, retrieval/context caps, rule/fusion thresholds, missing-output/technical-failure policy, fixed denominators and S2/S3 fork contract; predeclared adverse CI scenario grid and official 1,000 outer × 10,000 inner calibration per scenario, with documented screening result. If calibration/eligible clusters fail, report exploratory results only after an explicit amendment.
5. **Access gate:** restricted custodian verifies each of W7's 16 evidence-reference gates against independent records, owner approves actual sealed access, runner records actor/time/input hashes. Metadata-only readiness reports cannot authorize access themselves.

The future create-only runner must emit `preflight.json` (gate refs/status, exact SHA pins, actor/time), `rq1-pairs.jsonl` (all attempted primary pairs, three-class references, V2/V3 predictions, same evidence/NLI checks, failures), `rq2-incidents.jsonl` (all attempts, identical S2 fork hashes, semantic fact coverage and all emitted factual claims), `rq3-strata.jsonl` (independent A/B provenance and compatible populations), `metrics.json` (numerators/denominators, per-class F1, FSR, Review Rate, CFR/UCR/CSA where adjudicated, NA reasons, component counts and uncertainty), `failures.jsonl`, and a hash manifest. Source and gold payloads remain private; a public-safe report exports aggregate findings only. No positive result is required.

**Execution order after gates:** (a) source admission and independent annotation; (b) split/method/failure-policy seal; (c) non-test calibration and pass/fail disposition; (d) custodian unseal; (e) one create-only final run and integrity check; (f) aggregate/negative-result report. Any post-unseal method change requires a versioned amendment and new authorization. The exact final-run CLI and output validators must be implemented/tested against synthetic sealed-shape fixtures *after* the input/method contract is approved; it is not represented here as an existing executable command.

## D-043 Option B determination

The approved D-038 already completes an **internal engineering feasibility** deliverable. D-043 B would add a ten-scenario descriptive development study using existing PDS data and D-041 pins, optionally one admitted external simulation. It retains original M1–M4 and confirmatory RQ1–RQ3 as incomplete. Current descriptive RQ1 is negative for V3 versus V2 on original prose; RQ2 execution exists but CFR/UCR/CSA are NA without new semantic judgments; RQ3 has no qualified B. Option B is the shortest defensible personal-capstone path if the report states these limits. It cannot support generalization, non-inferiority, independent-gold or completed three-RQ claims. Source rights, custody, factual support and honest negative results remain mandatory.
