# W3-04 development benchmark/report v1 — 2026-11-01

**Disposition:** DONE for D-031 synthetic development engineering. Real pilot retrieval Recall@k and human-gold verifier F1 remain **NOT RUN**. The original W3 research-data target is not met by this synthetic run.

## Fixed input and execution

- The [fixture](../tests/fixtures/w3_development_benchmark_v1.json), SHA-256 `a05b8e89d5e53b684f01fd41d6de96df908f6ce52b27acbbb90122096aa893c5`, contains only authored synthetic event text, six V1 training pairs, four retrieval queries and six separate evaluation pairs (two each Supported, Contradicted and Insufficient). The train and evaluation incident/evidence/pair IDs are disjoint. Both remain in the single `SYNTHETIC` lineage; this is **not** an independent held-out generalization test.
- The [runner](../scripts/w3_development_benchmark.py) fits V1 on the six synthetic training pairs, runs the existing BM25 retrieval and the pinned local V2 NLI model on the fixed evaluation cases, then applies the unchanged [synthetic metric harness](../src/egis_soc/development_benchmark.py). V2 uses revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd` with the seven cache file hashes matched to the prior private smoke. Offline flags were set before model loading; no remote inference or PDS-01 event/label read occurred in this run.
- The create-only private [manifest](../../egis-w2-backup/pds01/w3-development-benchmark-v1/manifest.json) has SHA-256 `13ce02dcf99af820fac100f90181f6d9ac4d071c54532b63a234390bb9eee49a`. It pins the fixture, relevant code, model files and three output hashes. `result.json` records every ranked evidence ID, prediction, expected synthetic answer, scores, truncation flag and error category, without claim/evidence text. Separate V1/V2 experiment logs record provenance, seed, code hashes, metric denominators and explicit real-metric `NOT_RUN` status. The runner's `--check` rehashes these files and recomputes metrics and errors from the per-case rows.

## Observed synthetic diagnostics

| Component | Cases / denominator | Result | Interpretation |
| --- | ---: | ---: | --- |
| BM25 Recall@5, Recall@10 | 4 synthetic supporting IDs in 4 queries | 1.000, 1.000 | All authored supporting IDs appeared by rank 5. |
| BM25 MRR | 4 synthetic queries | 1.000 | Each authored supporting ID was ranked first. |
| V1 three-class Macro-F1 | 6 synthetic evaluation pairs, 2 per class | 0.667 | Two errors: `EV-P2` Supported → Insufficient and `EV-P4` Contradicted → Insufficient. |
| V2 three-class Macro-F1 | Same 6 synthetic evaluation pairs | 1.000 | Six predictions matched the authored synthetic answers. |

V1's pooled confusion counts are S→S 1, S→I 1, C→C 1, C→I 1, I→I 2; V2's are S→S 2, C→C 2, I→I 2. No model predicted a false Supported label on these six toy pairs. These numbers check wiring, three-label mapping and per-case accounting. They do not estimate performance on SOC incidents or support a V2-over-V1, V3/V2, or safety claim. The previous private W3-03 diagnostic distribution and its three truncated cases remain separate `NOT_GOLD` observations, not metric truth.

## Validation and limitations

| Status | Check |
| --- | --- |
| PASSED | Four focused synthetic tests cover real BM25/V1 execution with a fake NLI backend, rejection of weak truth and foreign/overlapping IDs, metric/error tampering, and nonfinite serialization. `--check` passed for the new manifest and the pinned W2 checkpoint, W3 smoke and W3-03 QA manifests. |
| PASSED | Focused W3 development suite **37/37** and full offline unittest **411/411**, both exit 0. Editor diagnostics for the new Python files: zero. Final context checks are recorded in the [handoff](context/HANDOFF.md). |
| FAILED, corrected | The first real-model attempt stopped before writing because V2 reports `contradiction/entailment/neutral` probability keys. The runner now maps them using the unchanged V2 label map; a focused test and the complete rerun passed. No partial benchmark artifact was created. |
| EXPLORATORY | The synthetic scores and two V1 error cases above are engineering diagnostics only. Train/evaluation records share a synthetic lineage and were authored for a bounded wiring check. |
| NOT RUN | Real pilot Recall@5/10/MRR, human-gold V1/V2 Macro-F1, V3/V2 comparison, held-out test/OOD/B and original M1 evaluation. Source-specific owner acceptance and independent human annotations remain absent. |

**Research guard audit:** No controlled protocol/guideline, frozen split, gold label, test/OOD/B record, metric definition, research threshold or raw source was changed. The permitted evidence set and three labels remain fixed per synthetic case. Citation validity is not used as claim support. There is no independent human gold in this run, so no confirmatory denominator or comparison has been asserted.
