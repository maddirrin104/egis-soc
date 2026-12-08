# W5-02 synthetic claim/citation candidate extraction — 2026-11-11

## Boundary and output

[`atomization.py`](../src/egis_soc/summarization/atomization.py) reads a
**verified** W5-01 [generated draft archive](../experiments/w5_01_local_synthetic_v1/)
without calling the model or V3. It produces source-bound factual **candidates**
with deterministic IDs, exact text spans, separate citation-marker spans,
ordered fixed evidence IDs, parsed citation IDs, candidate claim type and
reason-coded review warnings. The output is `NOT_GOLD_NOT_VERIFIED`; no
Supported/Contradicted/Insufficient label is inferred from wording or from
the existence of a citation.

The parser splits clear sentence boundaries and never silently drops a
candidate. A conjunction or semicolon inside one sentence remains a single
candidate with `COMPOUND_BOUNDARY_REVIEW` because shared qualifiers and
citation scope may be ambiguous; it must be split/adjudicated before a gold
pair or a final factual assertion is fixed. Modal and negated wording remains
verbatim, with `MODALITY_REVIEW` and `NEGATION_REVIEW` flags. A possible
evidence-limit statement receives `CLAIM_TYPE_REVIEW`, not automatic
exclusion from factual assessment. Every automatically segmented candidate
retains `AUTO_SEGMENTATION_UNVERIFIED`; uncited candidates add
`UNCITED_FACTUAL_CANDIDATE`. These warnings implement a conservative
development handoff under the approved
[P-01/P-02 annotation rubric](annotation-guidelines.md), not a claim that
semantic atomization is solved.

The pairing rule supplies the **same ordered, retrieved incident evidence
set** to each candidate. Emitted citations must resolve within that fixed
set; unknown, duplicate, malformed or inline citation markers fail closed.
An uncited claim keeps the permitted evidence set and a review warning.
This stage checks ID validity/scope, not citation relevance or factual
support. It never expands retrieval across incident or tenant boundaries.

## Saved synthetic result and negative finding

The current [W5-02 v2 archive](../experiments/w5_02_synthetic_claims_v2/)
is create-only and binds the W5-01 manifest, exact draft/request/response,
extraction code and W5 contract hashes. Its manifest SHA-256 is
`5607ec8a680c590118fa31cf4a9baab9985c4f3cd7b56baf3e7bd77461f095f8`;
offline `--check` passed. It contains one factual candidate from the actual
synthetic local draft: ID `W5C1-6f382f9b625a14d98ae4`, claim span `0–60`,
source marker `[E1]` span `61–65`, fixed evidence/citation ID `E1`, and one
`AUTO_SEGMENTATION_UNVERIFIED` warning. No verifier prediction or gold label
is present. The [CLI](../scripts/w5_synthetic_claims.py) makes the same
create/check operation available for a new synthetic archive path.

The first [v1 archive](../experiments/w5_02_synthetic_claims_v1/) remains
untouched as a historical pre-hardening output. A regression test then
demonstrated that the W5-00 verifier could accept an unreviewed generated
candidate. The [W5 contract](../src/egis_soc/summarization/contract.py) now
rejects generated drafts on that authored-fixture-only verification path;
W5-04 must add a reviewed/generated-claim route. Because v1 pins the earlier
contract hash, its current-code `--check` correctly reports
`w5_02_claim_archive_drift`. The v2 archive was created at a new path after
the fix; no historical bytes or manifest were rewritten.

## Validation and open work

The [W5-02 tests](../tests/test_w5_atomization.py) cover exact spans and
replay, separate sentences, multi-evidence citation, uncited/modality/
negation/uncertainty routing, compound review, direct-refutation and
insufficient *wording without auto-labeling*, foreign/duplicate/malformed
citations, cross-scope rejection, archive tampering and the W5-00 gate.
Focused W5, W3/W4 regression and full offline suites run on generated
synthetic fixtures. No protected test/OOD, PDS-01 V0/V3, real annotation or
research metric is used.

W5-03 should render S1 with separate citation validity, relevance and support
diagnostics. W5-04 must require a validated atomic-claim review boundary
before running V3 on generated prose. The local model's citation marker is
only a reference candidate; it does not prove the proposition.
