# EGIS-SOC: Engineering MVP and Exploratory Academic Research

**Internal final report under approved [D-043 Option B v1](d043-exploratory-academic-scope-amendment-v1-2026-12-03.md), 2026-12-03.** This is a ten-scenario development feasibility study. PDS-01 is `AI_ASSISTED_SOLO_DEVELOPMENT / NOT_GOLD`, conservatively one `PDS01_ALL` lineage component. Original M1–M4 and confirmatory RQ1–RQ3 remain incomplete. Negative findings and missing judgments are part of the result, not exclusions.

## 1. Introduction

SOC analysts need concise reports after an incident is already scoped. A summary can omit important observed facts or assert details that the available evidence does not support. EGIS-SOC builds a local, evidence-grounded reporting path with source IDs, three-way claim verification, omission screening and analyst review. The owner-approved [original plan](EGIS_SOC_Ke_hoach_8_tuan.md) and [protocol](research-protocol.md) define a larger confirmatory study; this report covers the narrower approved development scope.

## 2. Problem statement

Input is an already triaged incident bundle and permitted telemetry. Output is a reviewable report whose factual claims cite scoped evidence. `supported` requires full factual support; `contradicted` requires direct refutation; missing evidence is `insufficient`. A resolvable citation does not itself prove support. Incident detection and autonomous remediation are outside scope.

## 3. Research gap

Existing work already studies SOC summary assistance, evidence-backed narratives, atomic checks and attribution. The [accepted literature matrix](literature-matrix.md) documents those overlaps; this project claims no first-system novelty. The engineering question here is whether a tightly scoped local pipeline can execute, reveal unsupported/omitted content and make its failures inspectable. The exploratory research question is how its fixed V3/S3 configuration behaves on accepted development evidence, including failure on natural prose.

## 4. Research objectives and scope

RQ1 descriptively compares matched V3 hybrid and V2 NLI-only decisions on 50 unchanged original prose pairs. RQ2 describes matched S3 versus S2 on ten saved development scenario forks. RQ3 is **NOT RUN** because no independent Environment B is qualified. The original hypotheses, 3-point pooled-UCR non-inferiority rule, independent gold, split and calibration gates remain future research. The [D-043 addendum](d043-exploratory-academic-scope-amendment-v1-2026-12-03.md) does not waive them.

## 5. Related work

[Kramer et al. (SOUPS 2025)](https://www.usenix.org/conference/soups2025/presentation/kramer) studied analyst use of LLM incident summaries and reported omissions and factual inaccuracies; their study motivates review but is not a matched EGIS verifier benchmark. [Yue et al. (Findings EMNLP 2023)](https://aclanthology.org/2023.findings-emnlp.307/) study whether cited references fully support generated claims, supporting the distinction between citation presence and semantic support. The [project literature matrix](literature-matrix.md) reviews further SOC narrative and atomic-verification systems and their incompatible populations. Prior-study rates are not imported as EGIS results.

## 6. Proposed and implemented architecture

The implemented development path is accepted source and immutable provenance → incident/tenant-scoped retrieval → local Qwen structured observed-field draft → atomic claim/citation binding → deterministic field rules plus pinned NLI → S2 keep/review fork → source-only omission candidates → at most two source-bound repairs with re-verification → final report and analyst review. [Architecture](architecture-v1.md) distinguishes this path from the sealed evaluation boundary. The current FastAPI/Streamlit [synthetic interface](w8-fastapi-streamlit-demo-2026-12-02.md) is a reproducible UI fallback; the private actual-model [review exporter](../scripts/final_claim_review.py) supplies cited evidence, repair traces and report export for accepted development runs. Live Splunk-to-report is not established.

## 7. Hybrid evidence verification

V0 applies deterministic full-proposition rules. V1 is historical TF-IDF/LR fitted and scored on the same 50 development pairs. V2 uses `cross-encoder/nli-distilroberta-base` revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`. V3 combines the same NLI input/logits with source rules and conservative fallback. The [D-041 manifest](../configs/engineering-release-2026-12-02.json) fixes model, label order, tokenizer budget, thresholds, prompts and fusion for this study. The original prose lacks the structured proposition or whole-text certificate expected by the released rules; rules are inapplicable on all 50 pairs. The current result is a schema-compatibility and effectiveness failure on that population, not a reason to change the frozen configuration.

## 8. Omission-aware summarization

S0/S1 create source-exact field claims from incident-scoped records. S2 keeps only permitted verified claims and saves a hash-bound fork. S3 reads a source-only operational inventory, proposes at most two repairs per scenario and re-verifies each accepted addition. The operational candidates are **not** independent critical facts. Source-field consistency checks inspect exact observed fields; they are not full semantic judgments of intent, causality or completeness.

## 9. Dataset and methodology

The [dataset card](datasets/d043-pds01-development-dataset-2026-12-03.md) records ten owner-accepted development scenario windows, **162,320 unique scoped evidence IDs**, 50 original reviewed claim–evidence pairs (**46 supported / 1 contradicted / 3 insufficient**) and 20 reviewed development facts (19 high/medium supported observable). The accepted loader rechecked file hashes and incident membership in this session. All ten scenarios remain one conservative lineage component; original run IDs are unknown. No held-out population, independent gold or B is substituted. Original text/labels and all archived outputs are unchanged.

The [RQ1 aggregate](../experiments/accelerated_research_20261202/rq1-summary.json) covers all 50 pairs, zero exclusions and missing outputs, 50/50 matched V2/V3 NLI inputs and three retained truncations. The [RQ2 aggregate](../experiments/accelerated_research_20261202/rq2-summary.json) identifies exactly ten saved final-v3 archives: seven new executions, three valid reused v3 executions. An initial S01 backend failure remains archived separately from its successful technical retry. All ten S2/S3 fork hashes and private archive manifests were verified in the existing aggregate/checks; new runs in this session are reported separately as demos, not added to the fixed RQ2 table.

## 10. Exploratory experimental evaluation

All numerical findings below are descriptive development observations. There is one conservative dependency component, a severe label imbalance and no independent test. No confidence interval, significance, safety or generalization claim is made. Metrics use fixed three-class definitions; `NA` means the required denominator or semantic judgment does not exist. The [figure script](../scripts/d043_exploratory_figures.py) reads only the saved sanitized RQ1 aggregate and pins its input/output hashes.

## 11. RQ1 results

| Arm | Macro-F1 | Supported P/R/F1 | Contradicted P/R/F1 | Insufficient P/R/F1 | False support | Review route | Rule applicability |
|---|---:|---|---|---|---:|---:|---:|
| V0 rules | .037736 | NA / 0 / 0 | NA / 0 / 0 | .060 / 1 / .113208 | 0/4 | 50/50 | 0/50 |
| V1 train resubstitution | .319444 | .920 / 1 / .958333 | NA / 0 / 0 | NA / 0 / 0 | 4/4 | NA | NA |
| V2 NLI | .281305 | 1 / .173913 / .296296 | .024390 / 1 / .047619 | 1 / .333333 / .500000 | 0/4 | 1/50 | NA |
| V3 hybrid | **.037736** | NA / **0** / 0 | NA / 0 / 0 | .060 / 1 / .113208 | 0/4 | **50/50** | **0/50** |

Rows are reviewed development truth and columns predicted S/C/I. V2 confusion rows: S `[8,38,0]`, C `[0,1,0]`, I `[0,2,1]`; V3 rows: S `[0,0,46]`, C `[0,0,1]`, I `[0,0,3]`. V0 equals V3 on this population. V1 predicts S on all 50, so its larger Macro-F1 is an in-sample majority-class artifact with 4/4 false supports. V3 is **.243569 lower Macro-F1 than V2** and loses all 46 Supported recalls; its zero false supports arise from complete review/Insufficient routing, not demonstrated superiority. V2 itself incorrectly predicts Contradicted for 38/46 reviewed Supported pairs. Predicted Insufficient is 1/50 in V2 and 50/50 in V3; this is a decision distribution, distinct from a measured analyst-time benefit. Three NLI inputs were truncated and retained in the denominator.

![Development RQ1 scores](figures/d043-20261203/rq1-macro-f1-supported-recall.png)

![Matched V2/V3 confusion](figures/d043-20261203/rq1-v2-v3-confusion.png)

The earlier accepted retrieval diagnostic found the fixed supporting ID in top five for **37/46** Supported pairs, top ten for **39/46**, MRR **.6002**; the four C/I pairs do not have an eligible supporting-ID denominator. Across those 50 queries, retrieval p50/p95 was **1.044/12.760 s**; paired V2/V3 call p50/p95 **.372/.453 s**. Those latter timings are shared compare-call observations, not independent arm speed measurements. The [earlier archived report](w8-academic-feasibility-report-2026-11-27.md) supplies the retrieval rank/latency receipt; current full50 uses the unchanged accepted source and pair population.

## 12. RQ2 results

| Matched fixed population | Observed count |
|---|---:|
| Actual-model scenario S0/S1 attempts completed | 10/10 (20 saved generations) |
| S1 generated → S2 kept / abstained / removed | 30 → 30 / 0 / 0 |
| S2/S3 identical fork checks | 10/10 PASS |
| Operational omission candidates, **unadjudicated** | 64 |
| Source-only repair attempts / accepted after re-verification | 20/20 |
| S3 final claims; retained S2 claims | 50; 30/30 |
| Exact local source-field checks on final claims | 50/50, machine assessment only |
| Citation ID validity/scope on final claims | 50/50, distinct from support |
| New source-first critical facts / independent gold | 0 / 0 |
| CFR / UCR / CSA and original non-inferiority test | **NA / NA / NA / NOT RUN** |

Each scenario has three S2 claims and two accepted repairs, yielding five final claims. Omission-candidate counts are six in eight scenarios, seven in S11 and nine in S12. The 64 candidates do not establish 64 missing critical facts. No structured NLI truncation occurred across 30 proposed claims plus 20 repairs. Existing owner-reviewed development facts supply a possible CFR reference set, but explicit fact-to-S2/S3 coverage judgments are absent. The 50 emitted final claims lack owner semantic support judgments; source-field match and citation validity cannot be renamed UCR or CSA. The original 3-point pooled-UCR non-inferiority hypothesis is not evaluated.

The [private blank owner packet](datasets/d043-owner-semantic-review-packet-2026-12-03.md) provides all 50 final claim texts/citations/cited source excerpts and 38 fact-stage coverage rows for optional new descriptive metrics. No judgment in that packet is prefilled, and the prior 70 accepted development decisions are not repeated. The additive [completed-review checker](../scripts/d043_review_metrics.py) now validates immutable packet membership/text and private owner-entered copies, preserving per-metric NA for missing/uncertain answers. It records, but cannot authenticate, reviewer attribution; it does not create independent gold. [Exact commands](d043-final-demo-and-reproduction-2026-12-03.md) are available; no completed new human review has been supplied.

## 13. Error analysis

The main fixed-population failure is representation mismatch: original natural prose carries no structured field certificate, yielding rule applicability 0/50 and universal V3 review routing. The frozen NCA v1 diagnostic tried to extract original prose without using PDS labels: **42/50 out-of-grammar**, **8/50 nonexact-span**, **0/50 applicable** on the unchanged original population; original natural-draft retention was **0/3** in the separate pipeline check. [NCA report](nca-remediation-2026-12-02.md) preserves these negative results. They do not authorize tuning on the same 50 pairs. In contrast, authored structured benchmark scores are high because their claims fit the field grammar; the [engineering report](engineering-mvp-final-report-2026-12-02.md) describes those benchmarks. Different claim populations cannot be presented as one matched quality comparison. S01's initial backend outage was technical, not a removed failure case; its retry uses a new archive.

## 14. System demonstration

An actual local-model S05 development run was executed again on 2026-12-03 with the pinned Qwen/NLI path and create-only private archive, then archive `--check` and source-review export `--check` passed. It produced five final claims, including two repairs, with five valid scoped citations and five machine source-field matches; semantic owner review remains pending. The new run is a **demonstration**, not an eleventh RQ2 scenario or a replacement for S05's fixed saved archive. The private review HTML shows incident selection via the chosen case, retrieved evidence excerpts, claim text, V3/review status, citations, repair trace and report view. [Demo commands](d043-final-demo-and-reproduction-2026-12-03.md) also retain the existing FastAPI/Streamlit two-case synthetic fallback and explain the separate optional analyst audit store.

## 15. Efficiency evaluation

The fixed ten-case RQ2 archives record **13,188 prompt** and **8,394 output** tokens over 20 S0/S1 generation calls (S0 6,109/4,271; S1 7,079/4,123). Their summed stage generation latencies are S0 **333.524 s** and S1 **343.585 s**; these sums are not throughput or full pipeline latency. The fresh S05 demonstration recorded **108.925 s** runner wall time, retrieval **.174 s**, S0/S1 LLM **49.839/35.982 s**, cold Python NLI load **21.181 s**, and 1,318 prompt/842 output tokens. Its Python process-tree RSS **799,875,072 bytes** was a point observation and excludes the separate Ollama service. A separate sampled actual-model profile and its measurement boundary are documented in the [resource receipt](d043-actual-resource-profile-2026-12-03.md). The earlier synthetic worker high-water must not be used as actual-model memory. No concurrency, GPU energy, Ollama peak or production p95 claim is supported.

## 16. Security and threat model

The [threat model](threat-model.md) treats logs/CTI as untrusted data, restricts retrieval by incident and tenant, keeps original hashes/provenance, routes unsupported claims to review and prevents private telemetry from entering public artifacts or hosted LLMs. Source rights, S07 redaction, local model cache and protected private custody remain operational requirements. The local analyst review trail is an engineering control, not independent gold. The Splunk adapter has a bounded read-only search transport, but a live Splunk-to-admitted-report run has **NOT RUN** and requires separate authorization; it is not a D-043 B minimum gate.

## 17. Discussion

The data demonstrate an executable source-grounded structured workflow and a clear natural-prose compatibility failure. These findings jointly matter: high authored field-template performance does not rescue V3's zero Supported recall on the original prose. The 50 final source-field claims and 20 reverified repairs show pipeline behavior, while absent semantic judgments prevent a conclusion that S3 improves critical-fact coverage or safely controls unsupported claims. Negative and undefined results remain in the deliverable.

## 18. Limitations and threats to validity

One conservative lineage component, unknown original runs, source-specific simulation context, heavily imbalanced 46/1/3 labels, just four non-Supported pairs, in-sample V1, development exposure, fixed structured grammar and zero independent gold prevent inferential generalization. The source-only checks verify selected observed fields, not full incident semantics, completeness, attack success or causal attribution. Citation validity and source-field consistency cannot estimate CSA. RQ2's 64 operational candidates are not independently adjudicated omissions. Hardware/resource observations come from local single runs and exclude Ollama process usage unless explicitly measured. No independent Environment B, frozen final test or analyst productivity study occurred. Public release and live SIEM operation remain separately gated.

## 19. Future research

For original RQ1–RQ3, establish original-run provenance and source-specific rights/boundaries, independently annotate source-first facts and draft-derived S/C/I pairs, adjudicate disagreement, reserve genuinely independent B, audit lineage/duplicates, lock D-032/D-042 methods, calibrate non-test scenarios and run a custodian-authorized sealed evaluation. A new versioned prose adapter can be developed on fresh examples, with no tuning to the saved full50 diagnostic. These tasks are deferred under D-043, not retrospectively completed.

## 20. Conclusion

Under approved Option B, EGIS-SOC has a reproducible engineering MVP and a bounded ten-scenario exploratory development study with a negative RQ1 prose result and descriptive RQ2 pipeline results. RQ3 is deferred. The present evidence supports **engineering feasibility and transparent failure analysis**, not hybrid superiority, improved coverage, non-inferiority, independent generalization or original M1–M4 completion. The [acceptance matrix](d043-option-b-acceptance-matrix-2026-12-03.md) separates verified completion from remaining owner review and deferred research.

## References and reproducibility

Primary external sources used for context are [Kramer et al., SOUPS 2025](https://www.usenix.org/conference/soups2025/presentation/kramer) and [Yue et al., Findings EMNLP 2023](https://aclanthology.org/2023.findings-emnlp.307/). The [literature matrix](literature-matrix.md) provides the broader reviewed bibliography and verification limits. Project claims trace to the [dataset card](datasets/d043-pds01-development-dataset-2026-12-03.md), [saved RQ1](../experiments/accelerated_research_20261202/rq1-summary.json) and [RQ2](../experiments/accelerated_research_20261202/rq2-summary.json) aggregates, [D-041 manifest](../configs/engineering-release-2026-12-02.json), [figure manifest](figures/d043-20261203/manifest.json), private archive checks and the [reproduction commands](d043-final-demo-and-reproduction-2026-12-03.md). Private raw sources, labels and outputs cannot be reconstructed from the public-safe repository alone.
