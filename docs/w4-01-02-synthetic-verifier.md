# W4-01/02 synthetic V0 rules and V3 fusion — 2026-11-05

**Scope:** authored synthetic train data through the [W4-00 input](../src/egis_soc/development/contract.py). This engineering implementation does not authorize PDS-01 V0/V3 use, pilot scoring, held-out/OOD/B access or a confirmatory RQ1 claim.

## V0 controlled claim grammar

The [rule engine](../src/egis_soc/development/rules.py) accepts only one complete atomic assertion in this exact form:

`record=R1; event=logon; actor=alice; host=WS01; time=2026-01-01T00:00:00+00:00; outcome=success`

Each contributing normalized synthetic event must carry the same explicit `event_data.record_ref`. Entity rules compare `actor` and `host`; the temporal rule compares timezone-aware UTC instants; event-semantic rules compare `event_type` and `outcome`. All asserted fields must be present and unambiguous across the matched records. A missing record/field, malformed value, conflicting value or case-only identity variant yields `insufficient` and review. A direct field mismatch yields `contradicted` only when the rest of the assertion is fully observable and unambiguous. Multiple fragments may combine only through the same record reference. Other same-incident events cannot rescue missing fields. Free-form W3 claims are outside this narrow grammar and abstain; this limits rule coverage honestly rather than treating prose keyword matches as proof.

The citation rule reports absent, invalid and same-incident but irrelevant cited IDs separately. An irrelevant ID remains valid in `citation_checks`, but its rule trace requests review. Citation defects do not change the factual S/C/I verdict; they cannot add evidence to the fixed pair set. The four versioned traces (`citation`, `entity`, `temporal`, `event_semantic`) provide per-rule applicability and reasons for later coverage reporting.

## V3 fusion and routing

The [V3 verifier](../src/egis_soc/development/fusion.py) evaluates V0 and calls the unchanged pinned `DevelopmentV2.predict` once through the W4-00 adapter on the **same frozen request**. Paired V2 and V3 outputs carry identical NLI scores, model ID/revision and truncation status. The shared NLI interpretation remains the original three-way argmax. V3's separate fusion abstention gate is version `w4-v3-synthetic-fusion-1`, recorded in each V3 output with the SHA-256 of its parameters. Its engineering defaults are top probability ≥0.60 and top-versus-second margin ≥0.15. They were predeclared for synthetic wiring and are explicitly **uncalibrated**, not selected from real labels, test/OOD outcomes or a performance search. W4-04 must review/calibrate and lock a permitted configuration before any controlled comparison.

Decision order: (1) a complete unambiguous direct rule refutation emits `contradicted`, with review when NLI disagrees, is weak/truncated or citation needs review; (2) unresolved rules emit `insufficient` and review; (3) complete rule support with truncated or low-confidence NLI emits `insufficient` and review; (4) rule/NLI disagreement emits `insufficient` and review; (5) complete rule plus high-confidence NLI support emits `supported`, with a separate review flag for citation defects. `Needs Review` is never a fourth label. The V2 model body and existing W4-00 `run_v2` behavior are unchanged.

## Guardrail findings

| Check | Finding |
|---|---|
| Same V2/evidence/checkpoint | **PASS for synthetic execution:** one V2 call, identical frozen input and score mapping; V3 records the pinned model revision. The V3-only fusion gate needs W4-04 pre-test review. |
| Full support versus missing evidence | **PASS for the controlled grammar:** every asserted field must resolve to the same unambiguous record. Absence cannot yield `contradicted`. Natural-language coverage remains limited and is reported as abstention. |
| Citation validity versus factual support | **PASS:** ID validity and relevance warnings are separate from the S/C/I verdict. |
| Leakage and gold independence | **PASS at input boundary:** only synthetic train, `NOT_GOLD` inputs. No real metric or independent gold was used. |
| Real RQ1/M2 and threshold lock | **NOT RUN / NOT MET:** accepted pilots and original M1 remain 0/10; no human-gold comparison, validation calibration or held-out test occurred. |
