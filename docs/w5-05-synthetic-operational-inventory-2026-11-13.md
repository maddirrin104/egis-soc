# W5-05 synthetic operational inventory and omission screen — 2026-11-13

## Scope and boundary

[The W5-05 module](../src/egis_soc/summarization/omission.py) uses only the
ordered, incident/tenant-scoped W3 hits and their W1 normalized source events.
It reads the already verified [W5-04 S2 fork](../experiments/w5_04_synthetic_s2_v2/)
and writes a **separate** create-only [W5-05 archive](../experiments/w5_05_synthetic_omission_v1/).
The S2 fork is not rewritten, and the operational inventory is never supplied
to S2. The W5-05 archive binds the source S2 manifest/fork hashes, exact output
hashes, match-policy version and W5-05 code hash. Offline `--check` rebuilds
the result from the verified parent without a generator or NLI call.

Each operational candidate records a stable ID, the source evidence ID,
incident/tenant, selected normalized attributes, source reference, raw-snapshot
digest, UTC timestamp, observability and uncertainty. The current parser accepts
only an exact synthetic `record_ref/event_type=logon/actor/host/outcome` schema,
with `success` or `failure`. Unsupported, missing or extra fields, duplicate
source records and conflicting records remain unresolved. Raw text and the
generator draft are not parsed into facts. Source-recorded is **not** a human
Supported label or proof that the normalization matches the underlying raw log.

The versioned match policy credits only a complete exact match to a Supported
S2 final claim. A free-form claim, conflicting attributes, or an unobservable
source candidate yields `unknown` and analyst review. An observable candidate
with no S2 mention is `candidate_unmentioned`, not a confirmed critical omission
or authorization to add a claim. This narrow rule can miss faithful paraphrases;
W5-06 may use the review trace but must reverify any proposed repair. Criticality
is `not_adjudicated`; CFR is `NOT_SCORED`. No independent `GoldFact` or
`EvaluationGoldRecord`, human label or generator-only candidate enters this
inference path.

## Observed synthetic run and validation

The pinned [S2 archive](../experiments/w5_04_synthetic_s2_v2/) has no final
claims. Its one retrieved synthetic logon record produced one observable
operational candidate and one `candidate_unmentioned` review item. There were
zero `unknown` items in this one-record run. The W5-05 manifest SHA-256 is
`1036d2f8ebd4ed8435aa45f6eee0ba93fd18b803129e32abe85ca301a9d046a5`;
the parent fork SHA-256 remains
`d19105d2faff4a9022ba4867b693749569003a95d9746367b249e11e1ada2758`.

Run from the repository root with `PYTHONPATH=src;scripts`:

```powershell
./.venv/Scripts/python.exe -B scripts/w5_synthetic_omission.py --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --check
./.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w5_omission.py' -q
```

[Focused tests](../tests/test_w5_omission.py) cover gold-shaped input rejection,
generated-only field exclusion, exact coverage, conservative semantic ambiguity,
source conflicts, no-claim review routing, create-only archives, tampering and
parent-fork drift. Five focused W5-05 tests, 35 W5 tests, 25 W4 tests and 39
W3 development tests passed. The offline archive check passed. A full-suite
count is recorded in the [task board](./context/TASK_BOARD.md) after validation.

## Research integrity audit

- **PASS:** no change to V0–V3, S0–S2, frozen split/gold, metrics, thresholds,
  research protocol, annotation guidelines, PDS-01 or the S2 parent archive.
- **PASS:** `candidate_unmentioned` and `unknown` are review states, never
  Supported/Contradicted/Insufficient labels or CFR denominator entries.
- **PASS:** source IDs and raw digests are carried through a verified scoped
  retrieval; the inventory is generated only after verifying the S2 parent.
- **UNKNOWN / future gate:** source normalization truth, independent human gold
  custody and blinding, real-data access separation, semantic paraphrase review,
  S3 repair/reverification and any RQ2 effect have not been established here.

Before real inference, audit the event normalization and source snapshot behind
each candidate against the existing [W1 contracts](../src/egis_soc/schemas.py)
and add owner-reviewed source/provenance checks; a matching digest alone is not
semantic validation. Before scoring, prove independent annotation storage and
blinding under the [annotation rubric](./annotation-guidelines.md), with an
access audit that fails when S3 can read evaluation gold. Before S3 uses a
free-form mention or adds a candidate, extend [the focused tests](../tests/test_w5_omission.py)
with reviewed semantic-match fixtures and run W5-06 V3 re-verification tests
against the unchanged [S2 fork](../experiments/w5_04_synthetic_s2_v2/).
These are pending gates, not outcomes of this W5-05 run.

This archive is synthetic engineering evidence, not an independent custody
attestation, real-pilot result or confirmatory evaluation.
