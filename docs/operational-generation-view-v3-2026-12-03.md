# Generation factual view revision 3 — before development batch

Actual synthetic UI smoke exposed a pipeline visibility mismatch: a generated
claim asserted tenant and source_ref, available to generation but absent from
ModernBERT's frozen compact factual representation; semantic fallback returned
Contradicted. The authored source provides those metadata values, so this is a
specific **missing model-visible evidence**, not an established direct refutation.
This observation is engineering diagnosis, not human gold or benchmark accuracy.

Version3 changes only generation's factual view/prompt: same full event_data and
timestamp/host/provider/channel/event_id as the existing compact serializer,
original evidence IDs as citation sidecars, and an explicit prohibition against
claims about pointers/tenant/custody/source_ref. Raw canonical evidence and
provenance remain unchanged in the report and resolver. Original v1/v2 prompts
remain selectable; config includes `generation_prompt_revision`, so the new view
has a distinct configuration hash. All arms still receive identical generated
claims and exact cited evidence; no reference label is read during generation.

Same generation model/digest/seed/temperature, v2 context/output budgets, <=6claims,
same retrieval and <=2repairs, same unmodified V5/checkpoint/native2048/serializer.
No post-evaluation threshold, denominator, source reference or research baseline
change. Freeze v3 before the first ten-incident development packet call; do not
adjust it from that batch's predictions/references. The packet is NOT independent
operational validation. No verifier candidate or human label is invented.
