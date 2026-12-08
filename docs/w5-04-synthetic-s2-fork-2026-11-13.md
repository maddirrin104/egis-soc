# W5-04 synthetic S2 verification and common fork — 2026-11-13

## Boundary and decision policy

[`s2.py`](../src/egis_soc/summarization/s2.py) consumes the fixed W5-01 draft,
W5-02 candidates, W5-03 S1 packet and a separate, exact-draft-hash-bound
`ReviewBatch`. Every candidate must have an ordered review record identifying
its original text, reviewer, rationale, atomic factual decision and citation
relevance/cited-set support. The current [review fixture](../tests/fixtures/w5_04_synthetic_review_v1.json)
is **authored synthetic engineering input**, not independent human review or
gold. A candidate marked `requires_review` is preserved and does not reach V3.
The software checks the review record's completeness and identity; it cannot
prove semantic atomicity from text alone. W5-00's authored-fixture verifier
gate remains closed to unreviewed generated candidates.

For reviewed factual candidates, S2 sends the **same ordered W3 evidence** to
the existing synthetic V3, recording S/C/I prediction, independent
`review_required`, citation checks, every rule trace, decimal-serialized NLI
scores, pinned model ID/revision, truncation, policy version/hash and failure
tag. Backend failure becomes Insufficient plus review and stops further
revision inference for that candidate; backend exception text is not archived.
The fixed evidence, generated text and source provenance remain unchanged.

The synthetic S2 policy keeps an original assertion only when V3 returns
Supported without review and every emitted citation is in scope, explicitly
reviewed relevant and assessed as a fully supporting cited combination. A
direct V3 rule refutation removes the assertion from the S2 final text while
retaining it in the trace. Every other unresolved assertion abstains and goes
to review. An explicit reviewer proposal may `qualify` or `correct` by creating
a **new claim ID and text**; S2 calls V3 again on that new claim and emits it
only if it passes the same support and citation gates. The original verdict is
never relabeled. This engineering policy does not establish that V3 or a
synthetic reviewer is factually correct on real telemetry. Citation validity,
relevance and cited-set support remain distinct from the claim's S/C/I status.

## One archived fork

[`w5_synthetic_s2.py`](../scripts/w5_synthetic_s2.py) verifies the W5-01/02/03
source archives, exact synthetic review fixture and locally pinned W3 NLI
cache before inference. It exclusively creates retrieval, original draft,
review, verification, S2 report, common fork and manifest files in
[`w5_04_synthetic_s2_v2/`](../experiments/w5_04_synthetic_s2_v2/).
The manifest binds every output, all three source manifests, W5-04/W3/W4 code,
the model cache files and the D-032 engineering policy. The offline check
revalidates these hashes and report/fork invariants without a model call.
`read_common_fork(..., arm="S2")` and the prospective `arm="S3"` return
the **same exact verified `fork.json` bytes**. S3 has not run; this proves a
shared starting artifact contract, not a completed paired comparison.
`operational_inventory_status=NOT_ACCESSED_S2` is in the fork. There is no
operational fact inventory or gold input in the S2 API or archive.

The actual pinned-model synthetic run evaluated one reviewed free-form claim.
V3 predicted **Insufficient**, `review_required=true`, reason
`RULES_UNRESOLVED`; S2 chose `abstain`, leaving **zero final claims and one
review item**. This is a negative engineering finding consistent with the
documented narrow V0 grammar, not an RQ2 result or support judgment from
independent gold. The fork SHA-256 is
`d19105d2faff4a9022ba4867b693749569003a95d9746367b249e11e1ada2758`;
the current v2 manifest SHA-256 is
`52a4364ed38de5664cacaca26b28260f88af6392405e3216bd1bb7ab4cc42716`.
An initial v1 archive was made before report-invariant hardening; it remains
untouched and its current-code check fails the code-hash gate. It is not the
current handoff. Local create-only hashes are not independent custody.

Offline check:

```powershell
$env:PYTHONPATH='src;scripts'
$env:PYTHONDONTWRITEBYTECODE='1'
& 'd:/ml-for-cs/project/.venv/Scripts/python.exe' -B scripts/w5_synthetic_s2.py --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --check
```

## Guardrail audit and remaining gates

| Finding | Status | Evidence / next check |
| --- | --- | --- |
| Review before generated-claim V3, exact draft/evidence identity, no gold/inventory input | PASS for synthetic implementation | [`s2.py`](../src/egis_soc/summarization/s2.py) and [focused tests](../tests/test_w5_s2.py) reject missing/reordered review, foreign scope and gold-shaped extra fields before inference. |
| S/C/I separate from review and citation status; no Insufficient→Supported relabel | PASS for synthetic policy | Original and revised claim IDs/assessments remain separate; an eligible final assertion needs a fresh Supported verdict and citation review. |
| Identical S2/S3 start | PASS for archive interface only | Both readers validate and return the same fork bytes. S3 behavior and later paired output identity remain NOT RUN. |
| Atomicity and citation semantics in actual generated drafts | UNKNOWN beyond authored synthetic fixture | The fixture supplies explicit judgments, but no independent human adjudication exists. Compound/mixed claims need separately reviewed atoms before real use. |
| V3 policy calibration and real PDS-01 use | BLOCKED | [D-032](context/DECISION_LOG.md) remains PROPOSED. [W2 source review](datasets/w2-pds01-final-blocker-resolution-2026-10-31.md) leaves rights, original-run/tenant/incident acceptance and human labels unresolved. No PDS-01 V0/V3 or final test/OOD/B was used. |

The accepted [protocol](research-protocol.md) still requires one identical
archived S2 state for the primary S3-versus-S2 contrast, followed by separate
S3 omission checking and controlled repair. W5-05/06/07 remain future work;
no CFR, UCR, CSA, final analyst report or confirmatory inference is claimed.
