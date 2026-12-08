# Generation budget revision 2 — declared before fresh batch

This is a separately versioned operational **generation configuration**, not a
verifier optimization or change to quality targets/population/metric definitions.
Original v1 remains available; all attempted smoke results are retained.

- First synthetic actual-model smoke completed in44.216s; its memory probe missed
  possible non-Ollama-named runner children, so that memory result is not accepted.
- First S03 smoke with v1 (4096context/768output) FAILED with
  `INCOMPLETE_ACTUAL_GENERATION` in53.172s. Original diagnostic did not preserve
  `done_reason`, so output exhaustion is a **hypothesis**, not a proven cause.
  No valid summary or accuracy score is inferred from that failed response.
- Before any fresh development batch or human-scored evaluation, add conservative
  UTF8 byte-BPE + actual template +256special allowance + full output reservation,
  verified against `/api/show` qwen35/gpt2/native context. Log actual usage and
  done_reason, reject incomplete output and any unverified context, no trimming
  or retries/fallback. Fix memory enumeration to include Ollama runner descendants.
- Candidate v2 config: same exact Qwen4B digest, same6-claim ceiling, same3events,
  same prompt/schema/seed/temperature and180s timeout; context16384/output1536.
  This budget is to be measured; it is not presumed to meet60/120s latency gates.
  Selection is explicit `--config configs/operational-runtime-v2.json`; no automatic
  escalation, no modified default v1, no changed ModernBERT/V5 or scientific arms.
- First new S03 v2 run is a disclosed engineering smoke on an exposed incident,
  not unexposed validation. Fresh batch, if then executed, locks v2 before call1;
  zero claims and all failures remain in its original ten-incident denominator.
