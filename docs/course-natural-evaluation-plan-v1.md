# Course natural-draft evaluation v1 — pre-execution plan

D-052 / COURSE_PROJECT_DEVELOPMENT / NOT_GOLD. This plan does not modify
the original research protocol. Both source lineages are exposed. There is
no independent final cohort. All new output is private and create-only.

- A: existing exposed diagnostics, kept immutable. B: one separate smoke
  on SOCBED host1/best-practice run 01, then SOCBED runs 03 and 05 in each
  host/logging configuration plus two existing PDS groups S03/S12. Windows,
  network-only and PDS records are reported separately as well as pooled.
  B is a bounded representative development sample, not a power claim.
  C: no eligible untouched population.
- S1 uses the existing three-record BM25 retrieval and Qwen 4B Q4_K_M, pinned
  digest, compact prompt revision 2, existing seed/temperature/context and
  token cap. S0* uses that same generator on first three source-time records,
  without BM25; it is bounded and still requests citations. One attempt per
  arm and included incident; no retry on unfavorable output. No generated
  claims are invented to meet a count. Freeze exact incident/event inputs,
  source digests, prompt implementation and reference rubric before scoring.
- RQ1: V2 released NLI argmax vs V3-course (same NLI forward on exactly the
  same claim/ordered evidence; add source-bound typed rules and conservative
  fusion). Keep released V3 separately. Lexical and review-only learned
  candidates are engineering comparators, not RQ1 substitutes. No training
  or calibrated confidence claims.
- Reference reviewer sees only claim(s) and cited minimized source fields,
  never verifier predictions. Require full support for S, direct refutation
  on the same bound event/entity for C; missing, partial or ambiguous evidence
  is I with reason. Keep original spans and citation IDs; a generated row with
  dependent/compound meaning is judged in full, not split into convenient
  successes. Report class counts and per-class metrics; an absent class is not
  evidence of that class's quality. Freeze references separately with SHA-256.
- RQ2: use S1's one Qwen response; S2 keeps only deterministic/full-proof
  Supported claims, then freezes exact bytes. S3 forks the same S2, only adds
  evidence-grounded repairs verified with the same verifier, no automatic
  analyst approval. Compare a category-first baseline and role-aware
  ranking at fixed cap 2; report 4/6 as theoretical bounds only unless a
  separate bounded development arm is actually executed. Neither ranker
  sees reference IDs/facts. Use existing SOCBED source-first proxies and PDS
  NOT_GOLD source-first inventory if provenance can be checked; report absent
  labels/reference groups explicitly rather than substituting verifiers.
- Retain failed/zero-output incidents; never treat transport/technical
  failure as a semantic label. Publish actual coverage numerator/denominator,
  unsupported claims and both citation metrics separately. Report counts,
  confusion, latency and sampled RSS; no independent interval or causal
  production generalization. A zero unsupported count is not non-inferiority.
- Targets: macro-F1 and accuracy >= 0.90, S precision >= 0.95, useful S
  recall, no increase in FSR, and CFR >= 0.90 without new unsupported repairs.
  A small exposed sample or absent classes cannot warrant automatic
  deployment; keep any candidate review-only unless gates independently pass.
