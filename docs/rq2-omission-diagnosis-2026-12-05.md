# RQ2: exact historical eight-fact diagnosis

**Historical exploratory only; formal CFR/UCR/CSA remain NA.** Ten matched archives
are selected by the exact manifest hashes in the
[historical summary](../experiments/accelerated_research_20261202/rq2-summary.json),
not by directory globbing. Every file pin, source ID list and S2 fork digest is checked.
No generation, inference, output rewrite or gold-to-detector transfer occurred.

## Mechanism verified against saved traces

The historical [runner](../scripts/remediation_actual_v3.py) builds inventory by retrieved
event order and alphabetically sorted field names, subtracts exact S2 predicates,
then considers only the first two remaining propositions. There is no criticality
ranking. In all ten archives, the actual two repair fields are ProcessGuid and
ProcessId, and their result is `reverified_supported`.

All eight AI-medium facts missing in S3 are Image facts. All are already in the
three retrieved source records, the reconstructed operational inventory and the
omission list. Their zero-based omission ranks are2 or4, outside the two-item cap.
Reconstructed selected propositions match the actual repair field/value/host/event/
evidence signatures exactly. Thus the stage is **repair selection / missing
criticality ranking**, not retrieval, fact extraction, semantic matching,
omission detection or re-verification rejection. No model call was made for those
unselected facts, so rejection and token-budget causality must not be invented.

| Case | Existing AI fact ID suffix | Field | Zero-based omission rank | Selected? |
|---|---|---|---:|---|
|S05|c0f739d618d3ebc40a91|Image|2|No|
|S05|d05f7afb65480fd32f90|Image|4|No|
|S06|9e5a3ef9318221519ed3|Image|2|No|
|S07|15ed9b8e4d716c850f06|Image|2|No|
|S07|62b618fe71d693875d9c|Image|4|No|
|S08|ecc9d33b1f0687665539|Image|2|No|
|S08|c4b9c2937e19c6e4d014|Image|4|No|
|S10|0abd6f463cc4c1bbfcf7|Image|2|No|

Full IDs begin `AI-RQ2-`. Exact evidence IDs, raw digests, field spans and per-fact
stage flags are private in `RQ2-eight-fact-stage-analysis.json`, bound by the
[diagnosis receipt](../experiments/final-quality-diagnosis-20261205-01.json).

## Meaning of the unchanged metrics

| AI exploratory proxy | S2 | S3 |
|---|---:|---:|
|Medium fact coverage|22/30|22/30|
|Factual claims|30|50|
|Source-supported claims|30/30|50/50|
|Added source-supported repairs|—|20/20|

The repair system adds valid low-priority recorded identifiers without improving
the AI-medium fact coverage denominator. More claims is not more critical coverage.
Medium/low classification remains provisional AI judgment, not independent gold.
The observed zero gain does not establish what a human critical-fact benchmark
would show. This population is not Operational48.

## Versioned improvement proposal — NOT IMPLEMENTED into historical pipeline

1. Preserve the same scoped retrieved evidence and immutable S2 fork.
2. Build inference-time inventory only from source/metadata; independently version
   provider/event field semantics and source-based salience before any scoring.
3. Deduplicate predicates; rank eligible missing propositions by operational
   salience and marginal *new* coverage, retaining explicit uncertainty and ties.
   Do not use held-out gold IDs, criticality or annotated coverage as features.
4. Choose at most two repairs, re-verify each full proposition and citation,
   stop/abstain on conflict, and log selected/rejected/unselected reasons and costs.
5. On a newly authorized development population, test inventory omissions,
   paraphrase matching, multi-evidence constraints, cross-scope rejection and
   same-S2-fork identity. Include negative cases where no safe repair is possible.
6. Freeze policy before matched scoring; assess CFR gain plus pooled UCR,
   introduced unsupported counts, CSA, tokens/latency and claim-count dilution.

No evaluation gold is passed to inference. No repair policy was fitted to these
eight exposed fact IDs. No after-score edit or claimed after-metric improvement.
