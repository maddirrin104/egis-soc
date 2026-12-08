# W4-03 matched synthetic V0/V2/V3 diagnostic — 2026-11-08

**Disposition: DONE for authored synthetic engineering only.** This is neither a real-pilot F1 estimate nor M2/RQ1 evidence. The original M1 and accepted D-028 development pilots remain 0/10. D-031 does not authorize PDS-01 V0/V3 use; no PDS-01 event, weak label, protected test/OOD/B artifact or final evaluation data entered this run.

## Fixed input and matched execution

- The [authored fixture](../tests/fixtures/w4_matched_synthetic_v1.json) was fixed before the model run at SHA-256 `f1b2965f170bd5453a5eec94627ffcbd9c86f8690c91a7c3502a54313f9812db`. It has ten synthetic **train** cases under one synthetic lineage, with five authored Supported, two Contradicted and three Insufficient answers. They exercise full support, two types of direct refutation, same-record multi-evidence support, missing/conflicting fields, irrelevant/absent citations, free-form unsupported prose and a long input. These authored answers are stored outside `VerifierInput` and are never passed to V0/V2/V3 inference. The synthetic lineage and hand-authored grammar make these numbers unsuitable for independent generalization claims.
- The [runner](../scripts/w4_synthetic_diagnostic.py) uses [the W4-00 contract](../src/egis_soc/development/contract.py) to freeze one ordered evidence set and pair ID per case. It evaluates V0 separately, then obtains V2 and V3 from one `SyntheticV3Verifier.compare` call on the **same request**. Per-case records contain ordered evidence IDs, a digest of the exact claim/evidence text, all three S/C/I verdicts, NLI scores, truncation, citation checks, per-rule traces, decision reasons, review flags and errors. V2/V3 NLI scores and model identity are identical in all ten cases; no retrieval changes a case's evidence set.
- V2 uses local `cross-encoder/nli-distilroberta-base` revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`. Offline flags were set before loading, and all seven model-cache file digests were checked against the earlier pinned W3 smoke. The V2 source hash was also checked against that smoke. V3 uses policy `w4-v3-synthetic-fusion-1`, SHA-256 `e63f713a72876e58f18dbb14112ac7a2cd86be66b5df49f1392db60b7a01ebf4`, with status **SYNTHETIC_PREDECLARED_UNCALIBRATED**. No policy parameter or V2 implementation was changed after seeing these results.
- The create-only [result](../experiments/w4_matched_synthetic_v1/result.json) has SHA-256 `1a454825997d3e315e05d2eb883d6fdcdc9ebc4a728d2a5da0605718b6314f7a`. The [manifest](../experiments/w4_matched_synthetic_v1/manifest.json), SHA-256 `4e0d32dc51ac029d3d90ddfe71d7945dfff9f72c4d264f7c0a96f7111efb9684`, pins fixture, relevant source/runner, seven model-cache files, model revision, dependencies, policy hash and result hash. `--check` validates the saved cases and recomputes confusion, errors, routing and coverage; `--check --replay` reruns the pinned local model and requires exact result bytes. Neither option writes or replaces the saved result.

## Observed outcomes — synthetic engineering diagnostics only

| Case | Authored answer | V0 | V2 | V3 | V3 decision reason |
| --- | --- | --- | --- | --- | --- |
| W4-C01 | Supported | Supported | Supported | Insufficient | LOW_NLI_CONFIDENCE |
| W4-C02 | Contradicted | Contradicted | Contradicted | Contradicted | DIRECT_RULE_REFUTATION |
| W4-C03 | Supported | Supported | Supported | Insufficient | LOW_NLI_CONFIDENCE |
| W4-C04 | Insufficient | Insufficient | Insufficient | Insufficient | RULES_UNRESOLVED |
| W4-C05 | Insufficient | Insufficient | Supported | Insufficient | RULES_UNRESOLVED |
| W4-C06 | Supported | Supported | Supported | Insufficient | LOW_NLI_CONFIDENCE |
| W4-C07 | Supported | Supported | Insufficient | Insufficient | LOW_NLI_CONFIDENCE |
| W4-C08 | Insufficient | Insufficient | Supported | Insufficient | RULES_UNRESOLVED |
| W4-C09 | Contradicted | Contradicted | Insufficient | Contradicted | DIRECT_RULE_REFUTATION |
| W4-C10 | Supported | Supported | Supported | Insufficient | TRUNCATED_NLI_INPUT |

| Arm | Synthetic Macro-F1, n=10 | Errors | Routed to review |
| --- | ---: | --- | ---: |
| V0 | 1.000 | 0 | 5/10 |
| V2 | 0.576 | 1 C→I, 2 I→S, 1 S→I | 3/10 |
| V3 | 0.515 | 5 S→I | 10/10 |

The full three-class confusion counts and per-case errors are in the saved result. V2/V3 differ on 7/10 predictions but share the same NLI score vector on 10/10; V2 truncates one case. V0's entity, temporal and event-semantic rules are each applicable on 9/10 cases. Two cases have citation warnings; C06 still has factual support despite an irrelevant citation, and C07 has no emitted citation. **The negative result matters:** the current uncalibrated V3 policy routes every synthetic case to review and abstains on every authored Supported case. Four Supported cases hit the confidence gate and one hits the truncation gate. V0's perfect score reflects the deliberately narrow authored structured grammar; it does not establish field-rule reliability on free-form SOC claims. The ten cases were constructed for behavior coverage, so their class mix and macro-F1 must not be treated as a population estimate or used to tune thresholds post hoc.

## Validation and research boundary

| Status | Command or finding |
| --- | --- |
| PASSED | `PYTHONPATH=src;scripts .venv/Scripts/python.exe -B scripts/w4_synthetic_diagnostic.py --check`: exit 0; saved fixture, code, model, policy, result and aggregate checks matched. |
| PASSED | Same command with `--check --replay`: exit 0; second offline model run produced identical result bytes. |
| PASSED | `PYTHONPATH=src;scripts .venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w4_*.py' -q`: 19/19, exit 0. Four new tests cover one V2 call per case, evidence ordering, separate citation verdict, weak/gold/foreign-input rejection and saved-output tampering. |
| PASSED | W3 development regression `-p 'test_development_*.py'`: 39/39, exit 0. Full offline unittest discovery: 432/432, exit 0. |
| OBSERVED | The deliberately long C10 input had 677 tokens before V2's 512-token truncation. Transformers emitted a length warning during both runs; the inference completed and replay matched. |
| NOT RUN | Human-gold pilot V3/V2 F1, source-grounded error analysis, frozen draft-derived RQ1, test/OOD/B, M2 acceptance. |

**Next gates:** W4-04 must review the rules, shared threshold policy, truncation/serialization and error handling using permitted train/validation evidence, then obtain a pre-test lock before controlled comparisons. W4-05 still needs source-specific D-020 rights/scope/lineage approval, independently reviewed human S/C/I labels and explicit authorization for any PDS-01 V0/V3 diagnostic. Do not reclassify this fixture or its answers as held-out gold.
