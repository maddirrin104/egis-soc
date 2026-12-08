# EGIS-SOC academic feasibility report

**Accepted internal academic feasibility report, 2026-11-27, under [D-038 scope amendment v1](d038-academic-feasibility-scope-amendment-v1-2026-11-27.md).** EGIS-SOC processes an already triaged security incident bundle into a cited, reviewable summary. The offline synthetic prototype and local actual-model development path execute end to end. D-035 permitted the accepted PDS-01 development runs; D-038 accepts the internal engineering feasibility handoff. The original confirmatory RQ1–RQ3 comparisons have not been run, so this report makes no independent effectiveness claim.

## Abstract

Security incident summaries can omit relevant facts or state claims that available telemetry does not support. EGIS-SOC combines incident-scoped retrieval, atomic cited claims, rule and natural-language-inference verification, omission screening, controlled repair and analyst review. Ten owner-accepted PDS-01 development bundles contain 162,320 evidence IDs, 50 reviewed development claim–evidence pairs and 20 development facts, all outside independent gold evaluation. The original free-form actual-model baseline completed ten incidents but retained zero final claims. A separate structured-field candidate completed ten local-model S0–S3 development runs: 30 generated claims, 29 S2 retentions, one abstention, 20 source-only reverified repairs and 49 final field claims. A matched 18-case authored synthetic train diagnostic improved candidate V3 rule applicability to 18/18 and Macro-F1 to 0.944, but it is not independent evidence of generalization. The retained PDS-01 claims lack independent factual judgments; CFR/UCR/CSA are NA. These results support engineering feasibility with explicit quality limits, not improved factual correctness, critical-fact recall or out-of-distribution robustness.

## Problem and research questions

The input is a provided incident bundle with immutable source provenance and an incident/tenant boundary. The intended output is a structured report whose factual claims carry citations and a `supported`, `contradicted` or `insufficient` verdict, followed by analyst review. A citation is valid when it resolves inside the permitted bundle; a valid citation alone does not establish claim support. Missing evidence is insufficient rather than contradictory. EGIS-SOC does not detect incidents or perform remediation.

The approved [research protocol](research-protocol.md) defines three confirmatory comparisons: RQ1 compares hybrid V3 with NLI-only V2 using the same NLI checkpoint and evidence; RQ2 compares omission-aware S3 with verification-only S2 from a matched fork using Critical Fact Recall (CFR), Unsupported Claim Rate (UCR) and Citation Support Accuracy (CSA); RQ3 measures performance in an independently collected Environment B. These original hypotheses remain untested under the D-038 academic feasibility scope.

## Related work and reference limits

The accepted [literature matrix](literature-matrix.md) and dated [search log](literature-search-log.md) document six core primary-source reviews and a bounded R2 full-text follow-up. They identify prior SOC claim-to-evidence binding, atomic factual checking and three-way attribution verification. These overlaps prevent a first-system claim here. Citation coverage reported in prior systems is not semantic support precision, and their evaluation populations are not interchangeable with this project's development cohort. The matrix records unresolved screening and publication-search limits; this feasibility report does not assert a comparative advantage over those studies.

## Implemented method

The [architecture](architecture-v1.md) places source admission and immutable provenance ahead of inference. Within an authorized incident, structured filters and BM25 select evidence; a local generator drafts cited text; atomization separates factual clauses; citation and rule checks plus pretrained NLI produce verdicts; S2 removes or abstains on unverified claims. An operational fact inventory, derived from permitted evidence rather than evaluation gold, feeds an omission check. S3 accepts only controlled repair proposals and re-verifies added factual claims before the final report. The analyst view records review actions separately from independent evaluation labels.

The synthetic [offline integration](w8-00-synthetic-integration-2026-11-15.md) exercises positive and negative cases, including rejection of unsupported text and re-verification of a proposed addition. The [internal release candidate](w8-internal-rc-closeout-2026-11-21.md) seals 74 files for local use. The actual local-model path uses `qwen3.5:4b-q4_K_M` and the pinned `cross-encoder/nli-distilroberta-base` revision. The [accepted development adapter](../src/egis_soc/pds01/accepted_development.py) now maps hash-pinned normalized event projections to accepted v3 identities and checks complete incident membership. Retrieval and verifier calls receive source-derived event fields and a small fixed pair set; a separate explicit function loads development review rows for later scoring. D-035 permits this local development execution, not independent gold or final evaluation.

The structured candidate is an isolated development branch of this architecture: S0 sees a fixed three-record source view; S1 sees the top three incident-scoped retrieval hits and emits up to three JSON-schema field propositions; V0 and the pinned V2 NLI score each cited proposition; V3 combines them under unchanged fusion thresholds. S2 records keep/remove/abstain decisions and a fork hash before S3 reads the source-only field inventory. S3 tests at most two omission candidates and adds only claims reverified as Supported. The final analyst warning distinguishes observed fields from inferred attack outcomes. The bundle is an internal document/source/synthetic snapshot and depends on the protected working tree, local models and private PDS-01 data for full reproduction.

## Data and experimental boundaries

The PDS-01 guarded acceptance on 2026-11-21 produced ten development scenario bundles, 50 individually reviewed development pairs and 20 reviewed development facts. Its conservative lineage group is `PDS01_ALL`, with unknown original run identifiers. The [accepted inventory](w8-accelerated-development-checkpoint-2026-11-27.md) rechecked the acceptance report and all 30 scenario output hashes, finding 162,320 unique scoped evidence IDs and a pair distribution of 46 supported, one contradicted and three insufficient. The owner subsequently approved D-035 for local development execution. The review was AI assisted and single owner, so neither these labels nor the synthetic fixtures are independent gold. Original M1 remains 0/10. No real split was frozen for confirmatory evaluation, and an independent Environment B is not yet qualified.

The synthetic matched verifier diagnostic is an authored development set. It must not be used to tune against an archived answer key or treated as held-out generalization. The actual natural logon diagnostic uses an authored synthetic train fixture and one model generation. Model predictions in that run are observations about the implementation, not adjudicated accuracy measurements.

## Results

| Evaluation unit | Observed result | Interpretation |
| --- | --- | --- |
| Offline synthetic Engineering MVP | Positive/negative vertical slice and local review checks passed; 74-file internal RC integrity passed | Pipeline mechanics and local reproducibility within this scope |
| PDS-01 accepted development inventory | 10 bundles, 162,320 unique evidence IDs, 50 reviewed development pairs, 20 facts; 46/1/3 S/C/I pair counts | Source-derived development cohort, `NOT_GOLD`; no model score |
| Archived W4 matched synthetic diagnostic | V2 Macro-F1 0.576; V3 Macro-F1 0.515; V3 routed 10/10 cases to review and changed five authored Supported cases to Insufficient | Negative development diagnostic on authored cases; no RQ1 conclusion |
| Fresh actual-model natural train run | One cited generated candidate; V2 Supported with entailment 0.613892; V0/V3 Insufficient; S2 abstained; zero final claims | Actual execution passed; factual claim retention failed on this case |
| RQ1, RQ2 and RQ3 confirmatory outcomes | Not run | Missing eligible independent gold, method/calibration locks, original-run independence and B admission |

### Accepted PDS-01 development diagnostic

The private [full run](../../egis-w2-backup/pds01/development-experiments-v1/pds01-full-v2/) has manifest SHA-256 `f711d908658af809a5c5fffc9d3d62d5b685ff0d33d059fd9b07c099fcbc5e80`; its create/check commands passed. The run loaded each hash-pinned provisional normalized event projection once, recomputed every accepted v3 evidence ID, required exact accepted bundle membership, retrieved only within the incident/tenant boundary, and used the same pinned NLI output for V2 and V3. Fixed pair evidence IDs were supplied as V3 citations for this diagnostic; no reviewed labels or facts entered retrieval, model input or the verifier request. The first two private trial directories record failed attempts caused by experiment-writer bugs; they were not overwritten or used for metrics.

The accepted-data runtime was later isolated from the historical synthetic verifier contract because the W4 archive correctly rejected changed source bytes. The current [full-v3 run](../../egis-w2-backup/pds01/development-experiments-v1/pds01-full-v3/) has manifest SHA-256 `00435e6547c73ae55aa72ec9c06033189c5248dcc9f019c6e432db721d7642f2` and `--check` PASS. All 50 V0–V3 predictions, decision reasons, confusion matrices and retrieval reference ranks match full-v2 exactly. A private [14-file historical source snapshot](../../egis-w2-backup/pds01/development-experiments-v1/source-snapshot-d035-v1/) and its [checker](../scripts/pds01_historical_check.py) verify full-v2, the ten original actual archives and the first S06 replay without altering them. The W4 synthetic archive again checks against its original source hash.

Retrieval queried the 50 reviewed development claims against their own incident pools, retaining at most ten hits. For the 46 Supported pairs, the human-reviewed fixed evidence ID served as a development reference: 37/46 appeared in the top five, 39/46 in the top ten, and MRR was 0.6002. The four non-Supported pairs were excluded from support-reference recall because their fixed evidence need not support the claim. These are source-grounded, within-cohort retrieval diagnostics, not independent retrieval generalization. Candidate pool sizes ranged from 184 to 74,669 events; S07 returned 42 hits across five queries, while the other incidents returned 50 each.

| Arm | Macro-F1 | Supported precision | Supported recall | False support | Review routing | Rule applicability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V0 rules | 0.038 | NA, no Supported prediction | 0/46 | 0/4 | 50/50 | 0/50 |
| V1 TF-IDF + LR, **in-sample** | 0.319 | 46/50 | 46/46 | **4/4** | NA | NA |
| V2 pinned NLI | 0.281 | 8/8 | 8/46 | 0/4 | 1/50 | NA |
| V3 rules + same NLI | 0.038 | NA, no Supported prediction | 0/46 | 0/4 | 50/50 | 0/50 |

The fixed three-class Macro-F1 assigns zero F1 to a class with no correct prediction. The denominator for false support is the four reviewed non-Supported pairs; one contradicted and three insufficient examples make this estimate unstable. V1 was fitted and scored on the same 50 pairs and one `PDS01_ALL` lineage group. Its 100% Supported recall and 4/4 false supports reflect a majority-class prediction, not a held-out model benefit. V2 predicted Contradicted for 38/46 reviewed Supported claims; three NLI inputs were truncated. All 50 V3 decisions were `RULES_UNRESOLVED` because the current structured grammar applied to none of the natural claims. These results show a real development quality failure and do not justify relaxing D-032 thresholds.

![Macro-F1 and Supported recall by development arm](figures/pds01-development-v2-metrics.png)

![V2 and V3 development confusion matrices](figures/pds01-development-v2-confusion.png)

The [figure manifest](figures/pds01-development-v2-figures.json) binds both aggregate plots to the private run manifest. Across 50 queries, retrieval latency was p50 1.044 s and p95 12.760 s; the large incident scans dominate. The paired V2/V3 call latency was p50 0.372 s and p95 0.453 s. The sequential run took 249.692 s including 24.568 s cold NLI load; sampled peak Python process-tree RSS was 1.710 GB. The separate Ollama service was not part of this verifier-only run or RSS tree. No LLM input/output token count is asserted for this run.

### Accepted PDS-01 actual-model baseline

Under D-035, the development-specific [actual runner](../scripts/pds01_actual_development.py) processed all ten accepted incidents with local Qwen `qwen3.5:4b-q4_K_M` and the pinned offline NLI model. Every group has a separate create-only private archive under [development experiments](../../egis-w2-backup/pds01/development-experiments-v1/). All ten final archive `--check` commands passed. S05 uses `pds01-s05-actual-v3`; the other groups use `pds01-Sxx-actual-v1`. Earlier S05 v1/v2 attempts recorded `GENERATION_TRUNCATED` and remain preserved. The baseline configuration fixed the generic `Image` retrieval query, top-five context, one-sentence request, 4,096 context tokens and 512 maximum generated tokens before the ten-case run.

| Groups | S0/S1 local generation | Strict S1 atomization | V2/V3 on emitted claim | S2/S3 final |
| --- | --- | --- | --- | --- |
| S01, S02, S03, S06, S07, S08, S11, S12 | Completed | `CITATION_POSITION_UNRESOLVED`: 8/8 | Not called after failed atomization | 0 claims, 0 repairs |
| S05, S10 | Completed | One cited claim each | V2 Contradicted 2/2; V3 Insufficient 2/2; both NLI inputs truncated | 0 claims, 0 repairs |
| **Total** | **10/10 executions** | **2 cited candidates; 8 fail-closed reviews** | **2 paired diagnostics** | **0 final claims, 0 repairs** |

Each run generated S0 from a bounded fixed five-event view and S1 from five incident-scoped BM25 hits. The runner reused the W5 local JSON backend and strict atomizer and the unchanged V2/V3 verifier. It stored prompts, drafts, citation decisions, an S2 fork and a source-only candidate inventory privately. It did **not** invoke the synthetic-only W5 `RetrievedIncident`/S2/S3 classes: those require raw-snapshot `EvidenceEvent` objects that this accepted redacted projection does not provide. Newly emitted claims had no independent semantic review, so the development runner routed them to analyst review and made no repair. Its S2/S3 outputs demonstrate conservative execution and provenance, not complete W5-equivalent real-data summarization quality. CFR, UCR and CSA are **NA** because the emitted claims and operational candidates lack eligible independent judgments.

The eight atomization failures share a concrete pattern: the model often emitted one long sentence with two to five inline citations, while the strict parser accepts citations only at a clause end. The existing W8 explicit-`and` splitter can safely segment one S06 draft into two source spans with review warnings; the other seven remain ambiguous and should not be split heuristically. The model also exceeded the requested 300-character draft length in most cases. These are generation/atomization quality failures, not evidence that the cited events support the text.

Across the ten runs, S0 used 9,756 prompt and 3,013 output tokens; S1 used 10,158 prompt and 2,627 output tokens. Per-incident total stage wall time had nearest-rank p50 74.491 s and p95 95.145 s (sum 726.114 s). S0 generation p50/p95 was 23.738/30.542 s; S1 was 22.083/28.995 s. The largest **point-observed** Python process-tree RSS was 1.186 GB; this is not a sampled peak and excludes the separate Ollama service. No analyst-time or throughput-under-concurrency benefit is inferred.

### Focused technical diagnosis

The [pinned synthetic NLI probe](../experiments/nli_synthetic_probe_v1/) checked actual tokenizer pair ordering and the local model config: `premise` precedes `hypothesis`, with labels 0 contradiction, 1 entailment and 2 neutral. A new natural entailment sentence was Supported (entailment 0.981), and a direct natural contradiction was Contradicted (contradiction 0.998), both without truncation. A neutral sentence was incorrectly predicted Contradicted (0.981 contradiction), while an entailment expressed as a structured field list was Insufficient (0.862 neutral). This small authored probe supports the code's basic order/label wiring and exposes a semantic/serialization limitation; it does not prove correctness over security logs.

A fresh [S12 actual-model v2 smoke](../../egis-w2-backup/pds01/development-experiments-v1/pds01-S12-actual-v2/) on the isolated runtime also passed archive checks and reached both local generation stages, but still failed strict citation placement and retained zero claims. The isolated [S06 replay v2](../../egis-w2-backup/pds01/development-experiments-v1/pds01-S06-citation-replay-v2/) passed archive checks and matched the first replay's cited IDs and V0/V2/V3 decisions exactly; it still retained zero final claims. These new versions validate the code boundary without replacing or improving the negative ten-case baseline.

The baseline PDS-01 S1 drafts were then inspected by citation structure without printing telemetry. All eight atomization failures placed two to five citations inside one long sentence. On fresh authored synthetic train examples, the existing W8 explicit-`and` splitter preserved positive and multi-evidence source spans and rejected foreign citations and ambiguous temporal joins (3/3 focused tests). The versioned [S06 replay](../../egis-w2-backup/pds01/development-experiments-v1/pds01-S06-citation-replay-v1/) used the saved draft, with **no new LLM generation**, and produced two separately cited, review-marked claims. Both V2 predictions were Contradicted and both V3 predictions Insufficient; final claims and repairs stayed at zero. Its manifest SHA-256 is `285776b3e804c5a9811b3939f3398097dfa786deb6e816635fc844457be7628a`, and `--check` passed. This improves auditable atomization for one explicit join only; the other seven ambiguous drafts and all factual-retention failures remain.

The fresh run's claim described a logon by an actor on a host but omitted the record ID and timestamp found in the source event. Its citation resolved inside the synthetic incident. The strict atomizer returned one claim; V0 marked its entity, temporal and event checks `MALFORMED_CLAIM`; V3 therefore returned `RULES_UNRESOLVED` despite the NLI Supported prediction. The final report kept no factual claim and asked for analyst review. This shows that fail-closed behavior is active for an incomplete proposition, while natural-language retention remains inadequate. The run used 324 prompt and 24 output tokens and recorded 22.812 seconds total stage wall time, including 10.265 seconds cold NLI load. A single run does not support p50/p95, peak memory, throughput or analyst-time estimates. The first create-only attempt was blocked before generation by a missing local cache setting; both the blocked and completed archives were preserved and checked.

### Versioned structured-field development candidate

A separate [candidate implementation](../src/egis_soc/pds01/structured_candidate.py) uses a constrained local-Qwen JSON schema for at most three atomic `observed_field` propositions. Each proposition carries an exact field/value, host, event code, optional UTC time and one to three retrieved evidence IDs. The parser rejects out-of-scope citations and malformed fields. Source-only evidence verbalization preserves the pinned NLI premise/hypothesis order and label mapping; a token-length guard rejects inputs above 512 before inference. Exact cited field, entity, event and time matching provides rule applicability without requiring record IDs or timestamps in a free-form sentence. Missing fields remain Insufficient, direct source refutation remains Contradicted, and the existing V3 fusion policy and thresholds are unchanged. This is a versioned development candidate, not an approved D-032 method lock.

The fixed [18-case synthetic train archive](../experiments/pds01_structured_train_candidate_v1/) checks against its source and manifest. Six authored cases per class cover positive, negative, ambiguous, temporal and multi-evidence conditions. Baseline and candidate arms used the same authored claims and evidence and the same pinned NLI checkpoint; only premise rendering and rule binding differ. The high candidate V3 score partly measures consistency with authored exact-field labels and **cannot estimate independent field performance**.

| Matched synthetic train arm | Macro-F1 | Supported precision | Supported recall | False support | Review routing | Rule applicability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline V2 | 0.538 | 5/10 | 5/6 | 5/12 | 5/18 | NA |
| Baseline V3 | 0.167 | NA | 0/6 | 0/12 | 18/18 | 0/18 |
| Candidate V2 | 0.560 | 5/7 | 5/6 | 2/12 | 1/18 | NA |
| Candidate V3 | 0.944 | 5/5 | 5/6 | 0/12 | 9/18 | 18/18 |

The candidate NLI still misclassified one multi-evidence Supported case as Contradicted; V3 withheld it. Candidate V2 falsely supported one insufficient extra-evidence case; V3 also withheld it. Another direct contradiction was falsely Supported by V2 and refuted by V3. These negative cases remain in the archive. No threshold was tuned to improve them.

The matched synthetic-train confusion matrices below use true rows and predicted columns in **Supported / Contradicted / Insufficient** order. Each row contains six authored cases:

| Arm | True Supported | True Contradicted | True Insufficient |
| --- | --- | --- | --- |
| Baseline V2 | 5 / 0 / 1 | 3 / 2 / 1 | 2 / 1 / 3 |
| Baseline V3 | 0 / 0 / 6 | 0 / 0 / 6 | 0 / 0 / 6 |
| Candidate V2 | 5 / 1 / 0 | 1 / 5 / 0 | 1 / 4 / 1 |
| Candidate V3 | 5 / 0 / 1 | 0 / 6 / 0 | 0 / 0 / 6 |

All four matched arms had zero NLI input truncations on these 18 cases. The confusion matrices in the earlier PDS-01 baseline figures remain separate and are not replaced by this synthetic table.

The [actual structured runner](../scripts/pds01_structured_actual_v2.py) performs two local Qwen calls (S0 fixed source view, S1 retrieved view), strict S1 parsing, paired V2/V3 verification, an S2 keep/remove/abstain fork, then at most two source-only S3 omissions reverified by V3. The fixed first three source records and top-three scoped retrieval are separate; the S2 fork hash is recorded before the S3 inventory is read. This realizes a bounded *development candidate* for S0–S3, not the complete W5 real-data critical-fact workflow. S3 inventory is an exact-field source inventory with unadjudicated criticality. Final claims are source-field observations and carry an analyst warning against inferring attack success.

Two answer-free synthetic smoke runs passed archive checks: `process` emitted and retained 2/2 S1 claims with 0 repairs; `authentication` retained 3/3 and reverified one additional repair, yielding 4 final claims. Both used actual local Qwen and pinned NLI, not test doubles. The first PDS-01 S12 candidate run with a 384-token output cap recorded `GENERATION_TRUNCATED` at S0 and was preserved as a failed v1 archive. A separate v2 runner increased only `num_predict` to 768; no older archive or baseline was overwritten. The v2 [S12](../../egis-w2-backup/pds01/development-experiments-v1/pds01-S12-structured-actual-v2/) and [S05](../../egis-w2-backup/pds01/development-experiments-v1/pds01-S05-structured-actual-v2/) archives both passed `--check`. Each emitted three S1 structured claims, kept all three at S2, reverified two source-only S3 repairs and finished with five final field claims. Neither had a truncated NLI input. S12 used 446/395 S0/S1 output tokens and 76.29 s total; S05 used 445/397 tokens and 78.32 s. Point RSS excludes the separate Ollama process. These claims have **no independent emitted-claim judgments**, so retention is not factual accuracy and CFR/UCR/CSA are **NA**. These first two candidate incidents used a different generation contract from the baseline.

The same frozen v2 configuration was then executed sequentially on the other eight accepted incidents with a private create-only archive and immediate `--check` after each incident. All **10/10** structured v2 archives passed source/output integrity. Each completed both S0 and S1 local generation, strict parsing, paired V2/V3, S2 fork and two S3 re-verifications. Across the ten: **30** S1 structured field claims, **29 kept / 0 removed / 1 abstained** at S2, **65** source inventory omission candidates, **20** S3 repair actions, **20** reverified repairs and **49** final field claims. The S08 ProcessId claim was source-exact and had V2 Supported, but V3 returned Insufficient with `LOW_NLI_CONFIDENCE`; it remained abstained. All 30 generated claims and 20 repairs were bound to retrieved incident-scoped evidence IDs, with no citation-scope violation in the saved traces; all ten S2 fork hashes are present. Zero S2 NLI inputs were truncated. These checks show execution and fail-closed routing, not independent factual precision.

| PDS-01 structured v2 group | S1 claims | S2 kept / abstained | Omission candidates | Reverified S3 | Final claims | Total seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S01 | 3 | 3 / 0 | 6 | 2 | 5 | 134.45 |
| S02 | 3 | 3 / 0 | 6 | 2 | 5 | 88.10 |
| S03 | 3 | 3 / 0 | 6 | 2 | 5 | 79.74 |
| S05 | 3 | 3 / 0 | 6 | 2 | 5 | 78.32 |
| S06 | 3 | 3 / 0 | 6 | 2 | 5 | 87.21 |
| S07 | 3 | 3 / 0 | 6 | 2 | 5 | 78.16 |
| S08 | 3 | 2 / 1 | 7 | 2 | 4 | 74.62 |
| S10 | 3 | 3 / 0 | 6 | 2 | 5 | 81.83 |
| S11 | 3 | 3 / 0 | 7 | 2 | 5 | 77.15 |
| S12 | 3 | 3 / 0 | 9 | 2 | 5 | 76.29 |
| **Total** | **30** | **29 / 1** | **65** | **20** | **49** | **855.87** |

The ten runs used 13,188 S0+S1 prompt tokens and 8,394 output tokens in total; median incident wall time was 79.03 s (range 74.62–134.45 s). The highest point observation of the Python process-tree RSS was 1,163.4 MiB; this is **not peak RAM** and excludes the separate Ollama service. There are no independent emitted-claim correctness or critical-fact judgments for this candidate, so CFR/UCR/CSA remain **NA**. The baseline ten-case zero final claims and the candidate 49 field claims are different generation/verification contracts; the observed increase cannot be interpreted as a matched quality gain or as completion of RQ2.

## Threat model and safeguards

Raw logs and CTI are untrusted inputs. A log line may contain text that resembles an instruction, a fabricated citation or an attacker-controlled field value. The local generator receives a bounded, source-derived projection; its JSON output is parsed against an allowlist and every citation must resolve to a retrieved ID inside the same incident and tenant. Source evidence and provenance remain immutable. The verifier tests factual support separately from citation validity; missing fields route to Insufficient, direct field refutation to Contradicted, and low-confidence V3 outcomes to abstention. S3 additions pass the same scoped checks after the S2 fork. Local-only model calls and private archives limit telemetry egress. These controls have focused tests and saved traces, but they are not a proof of adversarial robustness, operational safety or privacy under every threat.

## Discussion and validity limits

The verified engineering path limits accidental citation drift and keeps insufficient evidence visible to an analyst. It also exposes the main quality bottleneck: the generator can produce plausible cited language that lacks fields required by deterministic verification. Relaxing the hybrid gate to preserve this claim would change the research method without showing that the missing details are safe to infer. A new authored synthetic train population should test general proposition extraction and source binding before any D-032 policy review. Archived model diagnostics should remain evaluation records, not tuning cases.

PDS-01 has one conservative lineage component and heavily imbalanced development labels. Ten scenario folders do not imply ten independent incidents. Its accepted owner-assisted judgments cannot estimate generalization or replace independent critical-fact annotation. Synthetic perturbations cannot stand in for an independently collected OOD environment. The local review service is a single-owner engineering tool, not a validated SOC deployment or human productivity study. Public release also remains gated by source/dashboard rights and an exact staged-content approval.

## Future research retained from the original scope

Original M1 acceptance and further original-run acquisition, independent gold annotation, an independent Environment B, pre-test D-032 and W7 calibration locks, frozen final evaluation and RQ1–RQ3 testing remain future research under [D-038](d038-academic-feasibility-scope-amendment-v1-2026-11-27.md). Public release and live production integration require separate rights, security and owner decisions. The structured v2 implementation is selected for the academic development demo, while its confirmatory method status remains open.

## Conclusion and next evidence

EGIS-SOC has a reproducible offline synthetic prototype and an executable local actual-model development path. The original free-form baseline retained zero final claims across ten incidents. The separate structured-field candidate retained 49 source-field claims across ten development incidents, including one S2 abstention; these lack independent semantic judgments and do not establish factual accuracy. The owner approved this documented internal **Academic Feasibility Completion** under D-038. It is a completed engineering feasibility handoff with negative and positive development observations, while original confirmatory RQ1–RQ3 and M1 remain incomplete. The [final acceptance record](w8-academic-feasibility-acceptance-2026-11-27.md) identifies the accepted package and validation evidence.

## Reproducibility

The [academic reproducibility checklist](w8-academic-reproducibility-checklist-2026-11-27.md) identifies the exact private/public boundary, saved archive checks and remaining approval gates. The current offline synthetic demo archive is v17 and the current synthetic engineering package is v6; historical v14/v3 and intermediate v15/v4 and v16/v5 payloads were preserved when README and package source pins changed.

The repository remains a dirty `main` working tree at commit `0228669522df4eb2197a1bd982f9fa5e519d7986`; the new changes are not committed. The [demo instructions](w8-pds01-development-demo-2026-11-27.md) and [checkpoint](w8-accelerated-development-checkpoint-2026-11-27.md) record archive-check commands, cache settings, model identity, output versions and manifest hashes. The original synthetic W4 contract was restored byte-for-byte after isolating D-035 code; the old private D-035 outputs have an exact protected source snapshot. Current full-v3 and all ten structured actual v2 checks pass. These checks validate implementation and saved artifacts within their stated scope, not the pending research hypotheses.
Full offline regression on the final isolated source state passed **578/578 tests, exit 0**. Context consistency, Git diff, private custody, current and historical experiment archives, figures and the unchanged Internal RC manifest hash passed. No files were staged, and private raw/data paths did not appear in Git status. The first full run before isolation failed one historical source-pin check (577/578); the cause was fixed by restoring the synthetic contract and moving D-035 behavior into the separate runtime. Both outcomes are retained in the handoff.

**Final structured-candidate validation:** After the W8 README source-pin issue was resolved with create-only offline demo v17 and engineering package v6, `python -B -m unittest discover -s tests` passed **584/584**, exit 0. The preceding full run had 583/584 with only the W8 source-pin mismatch; no check was disabled. The owner has approved D-038 internal academic feasibility acceptance; this remains separate from incomplete confirmatory research.
