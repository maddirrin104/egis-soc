# EGIS-SOC exploratory synthetic engineering results

All pair labels are authored synthetic train answers; no independent gold
or confirmatory RQ1–RQ3 result is claimed. W8 natural output uses injected
fixed-logit/draft adapters. A separate actual Qwen/NLI train case is
reported without a quality or research claim. D-032 is uncalibrated.

| Arm | Supported F1 | Contradicted F1 | Insufficient F1 | Macro-F1 | Review |
| --- | ---: | ---: | ---: | ---: | ---: |
| V2 | 0.727 | 0.667 | 0.333 | 0.576 | 3/10 |
| V3 | 0.000 | 1.000 | 0.545 | 0.515 | 10/10 |

Confusion matrices (rows = authored answer, columns = prediction):

**V2**

| Answer | Supported | Contradicted | Insufficient |
| --- | ---: | ---: | ---: |
| supported | 4 | 0 | 1 |
| contradicted | 0 | 1 | 1 |
| insufficient | 2 | 0 | 1 |

**V3**

| Answer | Supported | Contradicted | Insufficient |
| --- | ---: | ---: | ---: |
| supported | 0 | 0 | 5 |
| contradicted | 0 | 2 | 0 |
| insufficient | 0 | 0 | 3 |

| Case | Drafts | Final | Valid final citation IDs | S2 actions | Repair |
| --- | ---: | ---: | ---: | --- | --- |
| w8_positive | 1 | 1 | 1 | {'keep': 1} | {} |
| w8_negative | 2 | 1 | 1 | {'abstain': 1, 'remove': 1} | {'reverified_supported': 1} |
| natural | 1 | 1 | 1 | {'keep': 1} | {} |
| actual | 1 | 0 | 0 | {'abstain': 1} | {} |

W6 synthetic stage-sum latency p50/p95: 1158200/1963500 ns; sampled peak process-tree RSS: 40742912 bytes. These are non-model measurements, not real incident throughput.

W6 R1–R6 transformations are archived; R5/R6 relabel remains HUMAN_REVIEW_REQUIRED. W7 secondary ablations replay the same pinned W4 V2 scores and input with unchanged policy; see evaluation.json for per-case variant predictions. They are exploratory only.

Actual local-model natural train case: 1 draft, 0 final; V2=['supported'], V0=['insufficient'], V3=['insufficient']. The generated wording omitted record ID and timestamp, so the closed grammar did not bind it; S2 abstained. No threshold changed.

N/A: semantic citation accuracy and W8 CFR/UCR/CSA lack independent gold; a single actual-model train case cannot establish quality; RQ1–RQ3 require method, gold, held-out and B gates. Negative V3 Supported-to-Insufficient transitions are retained in the table.
