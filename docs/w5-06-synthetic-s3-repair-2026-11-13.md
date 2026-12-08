# W5-06 synthetic S3 controlled repair — 2026-11-13

## Contract and research boundary

[S3](../src/egis_soc/summarization/s3.py) begins only after offline verification
of the existing [S2 common fork](../experiments/w5_04_synthetic_s2_v2/) and the
separate [W5-05 operational inventory](../experiments/w5_05_synthetic_omission_v1/).
It writes a separate create-only [S3 v2 archive](../experiments/w5_06_synthetic_s3_v2/)
containing the reviewed plan, report and manifest. The S2 and W5-05 archives
are not modified. The manifest binds their hashes, the fork bytes, S3 policy,
code and output. Offline `--check` verifies parent archives and replays claim
lineage from recorded V3 traces; it does not rerun the model or independently
attest that model inference occurred.

The versioned policy `w5-06-source-exact-v3-two-rounds-1` accepts at most two
additional rounds, including a valid zero-round outcome. An action is one of
`remove`, `qualify`, `rewrite`, `add`, or `abstain`. Removal only deletes a
present S2/S3 final claim. Qualification and rewrite target a V3-assessed S2
abstention, preserving its original ID/text/citations in lineage; unreviewed
non-atomic candidates cannot enter this route. Additions use a W5-05
`candidate_unmentioned` source fact. Every added or changed assertion must
equal a fully observable source candidate's exact statement, cite exactly its
source evidence IDs, have a reasoned synthetic reviewer audit, and receive a
fresh V3 Supported verdict without review or truncation. This deliberately
narrow synthetic parser does not authorize free-form paraphrase repair.

The entire plan, source fact IDs, citation scope and possible target IDs are
checked before any V3 call. A changed/additional claim gets a new ID and a
recorded before/after text, evidence and citation chain; the original S2
assessment remains in the parent fork. V3 `contradicted` and `insufficient`
remain distinct predictions in the trace. Either non-Supported outcome stops
with `REPAIR_NOT_SUPPORTED`; a backend failure stops with `VERIFIER_FAILURE`.
An explicit abstention stops and routes to review. No missing candidate is
promoted to Supported merely because its citation exists. S3 recomputes
source-candidate mention status after repairs; removing a formerly covered
claim creates a new review warning. No operational candidate is evaluation
gold or automatically critical.

S3-only V3 call count and latency are separate from the parent S2 trace.
Model input token count is recorded when the local tokenizer is available,
bounded by the pinned 512-token input ceiling; otherwise it is `null` with
`NOT_MEASURED`. Repair-generation call/input/output tokens are zero because
this policy uses reviewed source-bound proposals rather than a generator.

## Observed archive and tests

The actual pinned synthetic [S2 report](../experiments/w5_04_synthetic_s2_v2/s2_report.json)
has zero final claims and one abstained claim. W5-05 has one source-only
`candidate_unmentioned` item. The authored [repair plan](../tests/fixtures/w5_06_synthetic_repair_plan_v1.json)
contains **zero rounds** because no repair proposal has been reviewed for the
saved run. The current S3 v2 archive therefore has zero additional V3 calls,
zero final claims, two review items, and `NO_REPAIR_PROPOSAL`; it is a negative
engineering result, not a claim of improved coverage. Parent fork SHA-256 is
`d19105d2faff4a9022ba4867b693749569003a95d9746367b249e11e1ada2758`;
S3 v2 manifest SHA-256 is
`fb36479567351024252f61beb9a4adbae502ab430609f3cf1db31755660c58dd`.
The earlier [v1 archive](../experiments/w5_06_synthetic_s3_v1/) remains
untouched; its current-code hash check fails after stop-reason hardening. v2
is the handoff.

A separate authored [one-add probe plan](../tests/fixtures/w5_06_synthetic_add_probe_v1.json)
was run against the same pinned local W3 NLI model, with its own create-only
[probe archive](../experiments/w5_06_synthetic_s3_add_probe_v1/). V0's exact
source-bound proposal was submitted to fresh V3, which returned
**Insufficient**, `LOW_NLI_CONFIDENCE`, `review_required=true` (entailment
`0.48363898550543544`, neutral `0.40384272237814417`, contradiction
`0.11251829211642045`). S3 rejected the proposed addition, retained **zero
final claims**, and stopped with `REPAIR_NOT_SUPPORTED`. The probe logged one
S3 V3 call, 74 model input tokens and 66,531,600 ns V3 call latency; this is
one local diagnostic, not a latency benchmark. Its manifest SHA-256 is
`058e0a855f26799f1e51c0e48af1e649fb13612fa56109cbfd12d56b6ccfe9be`;
offline `--check` PASS. The parent fork stayed identical. This negative result
shows that source-derived text and valid citation alone do not authorize
promotion when the existing V3 policy is unresolved.

Run from the repository root with `PYTHONPATH=src;scripts`:

```powershell
./.venv/Scripts/python.exe -B scripts/w5_synthetic_s3.py --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --check
./.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w5_s3.py' -q
```

[The seven focused tests](../tests/test_w5_s3.py) exercise zero rounds,
source-bound addition, S2-abstention rewrite/qualification, removal,
abstention, two-round cap, actual V3 re-verification with a fake backend,
insufficient support/failure stops, foreign/fabricated inputs, cost fields,
parent drift and archive tampering. They are synthetic engineering tests and
do not substitute for a pinned-model repair outcome. The separate pinned
probe above exercised a failed add. W5 **42/42**, W3 **39/39**, W4 **25/25**
tests and both current archive checks passed.
The full-suite result is recorded in the [task board](./context/TASK_BOARD.md).

## Experiment guard audit

- **PASS:** W5-06 only adds [S3 code](../src/egis_soc/summarization/s3.py),
  synthetic tests/fixture and a separate archive; V0–V3, S2, gold, splits,
  metric definitions and controlled protocol/guidelines were not changed.
- **PASS:** the verified parent fork, scoped evidence, source fact and citation
  IDs are checked before repair; fresh V3 traces and no-review Supported are
  required before emitting each changed/new factual claim.
- **PASS:** Insufficient is retained as its own V3 prediction and is never
  relabeled Supported; direct contradiction remains separate in the trace.
- **UNKNOWN / future gate:** human review of repair proposals, source
  normalization truth, independent gold custody/blinding, real-data access
  separation, semantic paraphrase repair and RQ2 effect are not established.

Before real inference, audit source snapshots/normalization under the
[W1 contracts](../src/egis_soc/schemas.py) and require actual analyst review
of proposed text and citations. Before scoring, use the independent gold and
access/blinding audits required by the [annotation rubric](./annotation-guidelines.md)
and run the paired S2/S3 locked evaluation under the
[research protocol](./research-protocol.md). A passing dirty-worktree suite
is not a clean-checkout reproducibility claim; W5-CP remains separate.
