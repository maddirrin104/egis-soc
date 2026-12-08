# W8-02 local-model adapter card (synthetic development)

## Generation

- Adapter: existing W5 `OllamaLocalBackend`, loopback `127.0.0.1:11434`, digest check before and after inference, JSON `draft_text` contract, untrusted-evidence system prompt.
- Installed model observed: `qwen3.5:4b-q4_K_M`, digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`, GGUF Q4_K_M, 4.2B parameter catalog size, llama.cpp runner. The W8 run used W5 prompt `w5-01-evidence-draft-prompt-1`, seed 31, temperature 0, context 2048, maximum output 192 tokens, one request at a time.
- Both W8 synthetic fixture generations ran. Raw JSON model responses, input/output token counts and hashes are in the create-only `experiments/w8_02_positive_llm_v1/` and `experiments/w8_02_negative_llm_v1/` archives. Generated text is a proposal, never a gold fact.
- Invalid JSON, missing digest, unavailable endpoint, truncation and timeout are reason-coded failures. Foreign citations fail atomization; missing citations stay visible and cannot be promoted.

## NLI and fusion

- Adapter: existing W3 `TransformersNLIBackend` under W4 `SyntheticV3Verifier`, model ID `cross-encoder/nli-distilroberta-base`, revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`, declared Apache-2.0. The adapter verifies the `contradiction, entailment, neutral` label order, caps input at 512 tokens and maps to `contradicted, supported, insufficient`.
- W8-02 requests `local_files_only=True`. On 2026-11-15 the pinned checkpoint was **not in the default local cache**, so tokenizer compatibility, NLI logits, runtime load time, V2/V3 predictions and repair re-verification with actual NLI were **NOT MEASURED at that time**. No model weights were downloaded or substituted.
- **2026-11-19 update:** W8-02C recovered the exact revision from the W6 backup, matched all seven historical W4 file hashes and copied it into a separate local cache. W8-02D loaded it offline and ran actual V2/V3 on saved and fresh synthetic drafts. The W8-specific `w8-02d-citation-aware-1` adapter maps explicit inline `and` clause citations to exact source spans with review warnings, while the W5 parser and model/policy bindings remain unchanged. The [W8-02D engineering report](../w8-02d-citation-aware-engineering-2026-11-19.md) records scores, negative outcomes and limits. On an authored synthetic Supported diagnostic, V2 and rules predicted Supported but V3 abstained (`LOW_NLI_CONFIDENCE`, entailment 0.545456); no gate was tuned.
- Offline tests use injected fixed-logit backends and label their packets `INJECTED_TEST_BACKENDS`; those traces are wiring checks, not pretrained NLI observations. The existing 0.60 top-probability/0.15 margin engineering policy and D-032 proposal are unchanged.

## Promotion boundary

The W8 diagnostic may reuse a fixture's authored synthetic citation review only for an exact claim-text and citation-ID match. Other generated claims receive `requires_review` and `not_assessed`; V2/V3 predictions remain diagnostic and cannot alone create a final Supported claim. An explicit source-record S3 addition can be reverified, but actual NLI is required in real mode. All packets are `NOT_GOLD`, and analyst approval does not create evaluation gold.
