# Verifier remediation checkpoint — 2026-12-01

**Status: PARTIAL; synthetic engineering only.** The internal D-038 handoff remains accepted; original M1 and confirmatory research remain incomplete. No PDS-01 result was used to select the candidate or rerun in this checkpoint. No production path, protocol, thresholds, historical artifacts or protected evaluation inputs were changed.

## Root cause and limits

| Observation | Evidence | Classification |
| --- | --- | --- |
| Free-form natural claims do not match the exact record/event/actor/host/time/outcome grammar | `development/rules.py` `_ATOM.fullmatch`; `tests/test_w4_fusion.py` checks `MALFORMED_CLAIM` and `RULES_UNRESOLVED` | Verified mechanism; the reported 0/50 applicability is historical, not independently replayed here. |
| V3 requires V0 `supported` before allowing NLI Supported, except direct rule refutation | `development/fusion.py` `compare` | Verified deliberate conservative policy, not proof of a coding defect. |
| A structured proposition does not name a unique event, yet one different event attribute can cause `DIRECT_FIELD_REFUTATION` | `pds01/structured_candidate.py` `FieldProposition.text` and `CandidateFieldRules.evaluate`; reproduction in `test_remediation_candidate_v1.py` | Verified logical risk: a nonmatching event alone does not establish the nonexistence of another matching event. |
| NLI order and mapping | `development_v2.py` calls tokenizer with premise first, claim second; requires id2label contradiction/entailment/neutral and uses stable softmax. Prior report documents a small actual-model sanity probe. | Source wiring verified; model-wide semantic correctness, label-reference quality, and the specific cause of 38/46 predictions remain unknown. |
| Three NLI truncations and zero-claim natural path | `w8-academic-feasibility-report-2026-11-27.md` | Historical, not independently rerun. Truncation is a contributing limitation, not established as the cause of all errors. |

## Candidate and synthetic comparison

`src/egis_soc/pds01/remediation_candidate_v1.py` adds an opt-in subclass. It preserves exact-field positive matching and scope checks, but converts field/host/event/time mismatches to Insufficient with trace `UNANCHORED_ATTRIBUTE_MISMATCH` and review. It does **not** implement positively anchored direct contradiction; that limitation may increase abstention and miss true contradictions. It is not wired into the accepted demo, any actual-model pipeline, or a research configuration. Remove the new module and its tests to roll back; no existing verifier is edited.

`scripts/remediation_unanchored_smoke_v1.py` is a five-case authored synthetic train diagnostic with fixed injected entailment logits, not actual NLI inference. One exact match is Supported and four unmatched attribute cases are Insufficient by the explicit open-world reference. Same request and fixed scores are used in each arm. Original structured V3 yields one Supported and four Contradicted; the candidate yields one Supported and four Insufficient. Both route four of five to review; V2 is Supported on five of five. This is an intentionally constructed regression for semantic behavior, not an independent performance benchmark, calibrated result, model-quality improvement, or generalizable evaluation. No confusion matrix or Macro-F1 claim is justified from this tiny non-independent sample. The earlier D-035 baseline and structured candidate use different populations and remain unchanged.

Reproduce with PowerShell: `$env:PYTHONPATH='src;tests'; $env:PYTHONDONTWRITEBYTECODE='1'; .venv/Scripts/python.exe -B scripts/remediation_unanchored_smoke_v1.py`. Focused tests: `.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_remediation_candidate_v1.py' -v` (same PYTHONPATH).

## Validation in this session

- `test_remediation_candidate_v1.py`: 4/4 PASS; `test_w4_*.py`: 28/28 PASS; `test_pds01_structured_candidate.py`: 4/4 PASS.
- With `PYTHONPATH=src;scripts`, offline Hugging Face settings and bytecode disabled, `python -B -m unittest discover -s tests -q`: **588/588 PASS**, 132.741 seconds, exit 0; no skips reported. Historical 584/584 is the earlier suite before these four tests, not a result independently recreated with that earlier source state.
- W8 synthetic archive v17 `--check` PASS; existing NLI synthetic probe `--check` PASS. Probe is saved actual model output, not a new inference: its neutral case was Contradicted and its structured entailment was Insufficient. `context_status.py --check`: Context OK. `git diff --check`: exit 0 with pre-existing CRLF warning.

## Open work and proposed method boundary

- Candidate needs uniquely identified event semantics, multi-evidence and direct-refutation design before it can identify genuine contradictions. Citation validity is not semantic support.
- This checkpoint does not improve or evaluate actual-model summaries, create independent data, choose thresholds, solve NLI truncation or reduce review rate. No separate 300–600-pair cohort, full matched original/candidate model benchmark, ablation, confusion figures, new model run, or independent judgments were created.
- A candidate requiring a unique source-bound record identity and an explicit contradiction/negation rule should be specified and tested on newly authored synthetic train cases. An applicability-aware fusion change and any D-032 confirmatory adoption need a versioned method proposal and owner approval. No policy change is approved by this note.
- PDS-01 is `NOT_GOLD`, one conservative lineage component; no independent validation or research-gate inference follows. Preserve its saved outputs and the ten S2 fork hashes. CFR/UCR/CSA remain NA without suitable reference judgments.
- Remaining P0: complete debugging and matched development comparison with fixed candidate and permissible fresh data; independent data/gold, independent B and D-032/W7 locks remain necessary before confirmatory RQ1–RQ3. P1: actual-model quality/review packets and resource profiling; P2: optional model alternatives.
