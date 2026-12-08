# Phase 4 resume — actual development execution, not independent evaluation

## A. Repository and recovery

Execution worktree: `D:/ml-for-cs/project.worktrees/egis-soc-phase-4-v5-validation-and-ood`.
Branch: `agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD
`0228669522df4eb2197a1bd982f9fa5e519d7986`. Original `main` checkout retains its
382 pre-existing short-status paths. No stage, commit, reset, clean, checkout,
stash, merge, push or removal. Both are uncommitted dependency snapshots, not a
new clean reproducible commit.

The previous recovery actually exists: all 981 baseline file hashes match the
original checkout; all noncontext recovery files match in the worktree. No
additive recovery was necessary. Existing Phase4 technical artifacts/receipt
were found, not assumed absent from the prompt's older handoff description.
The existing lock verifies 173 source pins, pinned model/tokenizer/config assets,
eight historical archive manifests and their content. V5 remains frozen.

## B–C. Work actually performed and task status

| Task | Status | Execution / remaining requirement |
|---|---|---|
| P0-01 safe recovery | DONE | Existing recovery verified, 981 hashes, no original mutation |
| P0-02 development V5 freeze | DONE | Existing candidate lock reverified; no source/policy/model change |
| P0-03 Blind10 | BLOCKED | Actual 0/10; item V4F-S03-002 presented without suggestions; awaiting owner judgment |
| P0-04 D-047 acquisition | BLOCKED | Actual approval/custody inputs absent; quarantine path absent; no download |
| P0-05 fair fresh benchmark | PARTIAL | Existing D-050 plus source-specific v1 proposal; actual retrospective adapter inference completed, but no fresh independent reviewed population |
| P1-01 eight false contradictions | DONE (provisional analysis only) | Existing locked audit verified; no reference adjudication or V5 tuning |
| P1-02 confidence calibration | BLOCKED / NOT RUN | No approved separate human-reviewed fit/check population; no metrics invented |
| P1-03 ModernBERT/V5 adapter | IMPLEMENTED + development-executed | Nine-arm real inference; two telemetry defects corrected; protected A/B execution still NOT RUN |

Changed [adapter](../scripts/phase4_ood_adapter.py) to version 2: historical
V2/V3 abstention is NA, not fabricated zero; V3 factual applicability excludes
the citation trace and `not_applicable` traces; semantic-only applicability is
NA. Extracted a pure aggregation helper; the protected scoring entry point
retains reference provenance validation and all existing authority gates.
Two failing regression tests reproduced both defects before correction.
Frozen verifiers, fusion and metric definitions were not changed.

Added [development replay](../scripts/phase4_development_replay.py) and
[binding/sealing tests](../tests/test_phase4_development_replay.py). The replay
has no arbitrary dataset option: only the pinned, exposed Phase3-48 is accepted.
Every request is rebound to accepted development source values and both archived
serializer hashes before any inference. Partial, changed or cross-boundary inputs
abort. Predictions and per-pair outputs are private, create-only, and sealed
before the separate reference-scoring phase. No new review packet was created.

## D. New actual execution results and validity limits

[Sanitized results](../experiments/phase4_development_replay_results_20261203.json):
48 actual ModernBERT calls, 48 historical baseline requests, nine arms over the
same 48 scoped requests. Hybrid and semantic-only reuse the exact same semantic
result/compact premise/checkpoint/2048 cap; no extra semantic inference for fusion.
The baseline forward count is not separately instrumented and is not invented.

| Arm | Macro-F1 | Supported precision | Supported recall | False support | False contradiction | Review |
|---|---:|---:|---:|---:|---:|---:|
| Rule-only | .666667 | 1.000000 | 8/16 | 0/32 | 0/32 | 48/48 |
| ModernBERT semantic-only | .522222 | 1.000000 | 8/16 | 0/32 | 8/32 | 48/48 |
| Frozen V5-SEH | .822222 | 1.000000 | 16/16 | 0/32 | 8/32 | 48/48 |

All ModernBERT and V5 predictions exactly reproduce their historical archives
(0 changed each). Confusion matrices, per-class metrics, ablations and pointer
strata are retained in the result artifact. Pointer-bearing n=16, pointer-free
n=32; this partition is diagnostic, not a human-audited equality certificate.

**Not fresh validation or independent gold.** The population is post-selection,
AI-authored, deliberately class-balanced, source-derived and a single
PDS01_ALL lineage. Rules access exact provenance sidecars omitted from semantic
premises. Equal scoped records do not imply equal model-visible information.
No result demonstrates hybrid superiority, safety, unseen-A validity or OOD
generalization. No CI/calibration metric is manufactured from these references.

Observed component-accounting p50/p95 milliseconds: rule .338/.699,
semantic 1166.130/3066.761, V5 1166.824/3067.650. These reuse shared model-service
time and are **not isolated per-arm end-to-end latency benchmarks**. Model-load
time and sampled shared-process-tree RSS are in the artifact, not intrinsic
model memory/PSS. A tokenizer warning concerns the historical 512-token arm;
actual ModernBERT-2048 predictions match the archives. No context policy changed.

The eight historical false contradictions remain provisional NOT_GOLD error
analysis: three missing-evidence negations, one unobserved outcome, four causal
claims; all semantic fallbacks, no truncation. The S03-long-024 process-creation
time/reference ambiguity still needs human adjudication, not silent relabeling.
See the [existing case-by-case report](phase4-validation-status-2026-12-03.md).

## E–F. Human/source readiness

Blind10 remains owner-reviewed development, 0/10 until an actual judgment arrives.
No labels, reviewer, owner reason or historical timestamp was fabricated.
Use the existing completed working copy and unchanged validator, not a duplicate
packet or the previously accepted 70 judgments.

D-047 remains PROPOSED: exact acquisition script SHA256
`98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f` matches;
existing metadata/size/MD5 reused without renewed screening. No reserved B path,
local archive, verified download checksum or receipt is claimed. Download is
distinct from inspection, admission, independence and final-test authorization.
The [single owner packet](proposals/phase4-owner-actions-2026-12-03.md) now includes
read-only PowerShell checks and precise custody/backup/retention/rights guidance.

Independent A: zero verified unused units. Independent B: not acquired/admitted/
qualified. New [source-specific fresh-A/matched-benchmark proposal v1](proposals/phase4-fresh-a-validation-v1-2026-12-03.md)
names new owner-operated Attack Range/Sysmon lab runs, prospective rights/custody,
template-ancestry isolation, arm-independent drafts, blind pair-manifest contract
and annotation budget by independent units. It is not source admission or an
approved protocol change. The active V3/V2 primary, hypotheses, endpoints,
statistical/Monte Carlo gates and RQ2 remain unchanged. RQ2 CFR/UCR/CSA are NA.

## G. Validation and observed failures

Focused suite: **21 PASS**, native exit 0. Full regression: **729 PASS**,
121.826 seconds, native exit 0. Final hash/context/whitespace checks are recorded
with actual counts/exits/log hashes in the
[resume receipt](../experiments/phase4_resume_validation_20261203.json), not
inferred from older 708/721 results. Engineering release pins: **158 PASS**.
Editor Problems found no errors in the four changed/new implementation/test files.

The first inference preflight failed before any model call/output creation:
the OOD custody checker was incorrectly applied to an inheriting development
child. Read-only inspection showed protected PDS root and child ACLs limited to
owner/SYSTEM/Administrators. The replay now verifies that protected ancestor and
the child's effective allowed principals/reparse status; no ACL was changed and
the OOD checker is untouched. Failed log/exit 1 retained; retry inference and
scoring both exit 0. Initial two repro tests FAILED as intended, then PASS.

Implementation/test changes: [adapter](../scripts/phase4_ood_adapter.py),
[adapter tests](../tests/test_phase4_ood_adapter.py), [replay](../scripts/phase4_development_replay.py),
[replay tests](../tests/test_phase4_development_replay.py). Also this report,
the existing owner packet, new source proposal, sanitized results/receipt and
the five context entry/state/board/handoff/decision files. Historical artifacts,
protocol/guidelines/configs/gold/splits and original checkout are preserved.

## H–I. Minimum next owner actions and continuation

1. Judge V4F-S03-002 with S/C/I, reason/span and actual reviewer; record actual
   receipt UTC, then continue the next unfinished existing Blind10 row.
2. Supply the actual independently retained D-047 acquisition-only decision
   path/hash, real custodian/account, non-cloud backup, retention date and rights
   acknowledgement, or HOLD. Do not send secrets.
3. For independent evaluation, decide a concrete fresh A source, independent
   reviewer/annotator assignments and versioned method/population amendment.

Continuation: read the latest context, verify Git and resume the first actual
owner response above. Do not repeat selection, tune the eight exposed errors,
alter frozen V5, manufacture human labels or use B for development. Real sealed
A/B scoring remains BLOCKED until its required evidence/gates are supplied.

### Executed commands (from the execution worktree)

```powershell
$env:PYTHONPATH = 'src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$py = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
& $py -B scripts/phase4_candidate_lock.py --verify experiments/phase4_v5_candidate_lock_20261203.json
& $py -B -m unittest test_phase4_ood_adapter test_phase4_development_replay -v
& $py -B scripts/phase4_development_replay.py infer --run D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/phase4-development-adapter-replay-20261203-01
& $py -B scripts/phase4_development_replay.py score --run D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/phase4-development-adapter-replay-20261203-01 --public experiments/phase4_development_replay_results_20261203.json
& $py -B -m unittest discover -s tests -v
& $py -B scripts/check_engineering_release.py
& $py -B scripts/context_status.py --check
git diff --check
```

Inference/scoring paths already exist and are create-only: do not rerun these
commands into the same destinations. For an integrity-only check use the freeze
verifier and `sealed_predictions` in the replay module; no inference is needed.
