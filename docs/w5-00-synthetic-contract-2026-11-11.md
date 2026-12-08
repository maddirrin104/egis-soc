# W5-00 synthetic contract and integration — 2026-11-11

## Scope and existing contracts

W5-00 uses approved W1 [`IncidentBundle` and `EvidenceEvent`](../src/egis_soc/schemas.py),
W3 [`DevelopmentData`](../src/egis_soc/development_data.py) and
[`DevelopmentRetriever`](../src/egis_soc/development_retrieval.py), and W4
[`VerifierInput`/`VerifierOutput`](../src/egis_soc/development/contract.py)
and [`SyntheticV3Verifier`](../src/egis_soc/development/fusion.py). The new
[`summarization/contract.py`](../src/egis_soc/summarization/contract.py)
provides only the missing draft/claim and verified-draft handoffs. It does not
change the approved W1 schemas, V2 checkpoint, D-032 thresholds, metric code,
controlled protocol, gold records, splits or held-out material.

```mermaid
flowchart LR
  A[W1 synthetic IncidentBundle + EvidenceEvent] --> B[W3 scoped BM25 retrieval]
  B --> C[RetrievedIncident with provenance]
  C --> D[Authored synthetic draft + atomic claim spans]
  D --> E[Fixed claim/evidence/citation mapping]
  E --> F[W4 V3 verifier]
  F --> G[StructuredDraftReport: S/C/I + review + traces]
  G -. future .-> H[Operational fact inventory + omission check]
  H -. future .-> I[Controlled repair, max 2 rounds + re-verification]
  I -. future .-> J[Final report + analyst review]
```

| Stage | Current contract / next interface |
| --- | --- |
| Incident input | W1 `IncidentBundle` and immutable `EvidenceEvent`; synthetic source and train scope only for this adapter. |
| Retrieved evidence | W3 `RetrievalHit` order, passage and provenance are checked against the W1 events and W3 data view. Zero hits fail closed. |
| Draft | `SyntheticDraft` contains authored text, generator identity, ordered retrieval IDs and stable SHA-256. There is no LLM call in W5-00. |
| Atomic claims | `AtomicDraftClaim` fixes unique ID, exact source span, claim text, permitted evidence IDs and emitted citation IDs. Semantic atomicity remains an author/extractor obligation. |
| Citation mapping | Citations must be within the claim's fixed evidence set; the W4 verifier still checks citation validity/relevance separately from factual support. Uncited claims are permitted and routed for review. |
| V3 result | `ClaimAssessment` retains prediction S/C/I, independent review flag, decision reason, citation checks, complete W4 rule trace and the original `VerifierOutput`. Backend failure is marked I + review + explicit W5 failure trace, without exception text. |
| Omission | **Future W5 task:** inference-time operational fact inventory must be derived only from permitted source evidence, never W1 `GoldFact` or `EvaluationGoldRecord`; compare against claims under a versioned rubric. |
| Repair | **Future W5 task:** propose remove/qualify/rewrite/add-supported-fact/abstain, cap at two rounds, reverify all changed/added claims and citations; preserve S2 fork for later S3 comparison. |
| Structured output | `StructuredDraftReport` is a verified draft packet with incident/draft identity, hash, evidence IDs, text and assessments. A final analyst-facing report is deferred until omission and repair are implemented. |

## Boundary and reproducibility checks

`retrieve_synthetic_incident` reparses W1 models, rejects foreign
incident/tenant references and structured gold, annotation, prediction and
verifier fields before retrieval, then builds W3 data with the existing
synthetic adapter. The retrieved passage, timestamp, source reference and raw
digest must match the original W1 evidence and derived W3 view. The digest
binds the synthetic snapshot; it does not establish that a real event is true.
No raw source or private PDS-01 path is opened.

`verify_synthetic_draft` checks exact ordered retrieval IDs and every claim's
evidence/citation membership **before** calling V3. The draft has no verifier
output or gold input, and its hash is fixed independently of V3 prediction.
The synthetic fixture's actual authored raw text digest is computed in the
[W5 tests](../tests/test_w5_contract.py). This API separation prepares future
arm-independent draft generation; confirmatory RQ1 still needs a frozen
generator/prompt/evidence snapshot, blinded independent annotation, fixed pair
manifest and pre-test audit under the [protocol](research-protocol.md).

The error fallback keeps an unresolved claim visible to analyst review. It is
not a final-run timeout/retry policy or an approved research scoring rule. No
S2/S3 omission or repair metric can be inferred from this packet.

## Git checkpoint proposal

At entry, `main` remained at `0228669` with 166 dirty status entries. W3 root
implementations and W4-03/04 artifacts include untracked dependencies, while
the W4-00/01/02 code checkpoint alone is not a clean-checkout runnable build.
Keep the historical W2 development manifest unchanged; its `--check` drift is
the pinned older HEAD, with matching pinned code hashes. This session makes no
commit. A reproducible checkpoint should first inventory/review the W2/W3/W4
dependency stack, exclude private data and unapproved controlled changes,
then verify a clean checkout and offline tests before recording a scoped W5
commit. Neither this proposal nor a passing dirty-worktree suite is a clean
checkout claim.

## Validation observed

With `PYTHONPATH=src;scripts`, `PYTHONDONTWRITEBYTECODE=1` and offline model
flags where relevant:

- `.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w5_*.py' -q`: **6/6 PASS**, exit 0.
- Pattern `test_development_*.py`: **39/39 PASS**, exit 0.
- Pattern `test_w4_*.py`: **25/25 PASS**, exit 0.
- Full offline unittest: **444/444 PASS**, exit 0.
- W3 development benchmark `--check`: **PASS**, manifest SHA-256 `13ce02dcf99af820fac100f90181f6d9ac4d071c54532b63a234390bb9eee49a`.
- W4 synthetic diagnostic `--check`: **PASS**, unchanged manifest SHA-256 `4e0d32dc51ac029d3d90ddfe71d7945dfff9f72c4d264f7c0a96f7111efb9684`.
- Editor Problems on W5 Python files: zero; `git diff --check`: exit 0; local links in this note resolve.

The integration test uses a deterministic NLI fake and authored synthetic
incident, not a real LLM call or a real-data research evaluation. A code-only
test cannot demonstrate future human-gold custody or a clean-checkout build.

## Status and next step

W5-00 is limited to synthetic development. W2 accepted pilots remain 0/10,
W4-05 remains BLOCKED, D-032 remains PROPOSED, and original M1/M2 are not
met. W5-01 should implement versioned structured draft generation and atomic
extraction on permitted synthetic inputs, keeping the draft independent of V3
for later RQ1; omission/repair follow as separate tasks. No AI-reviewed PDS-01
label is used as gold, and test/OOD/B remain sealed.
