# Phase 3 — pinned local semantic candidate comparison

These are general-language pretrained candidates, **not security-verification models certified by their publishers**. Model cards/configs were inspected before scoring. Exact downloaded-byte receipts: [candidate acquisition](../../experiments/phase3_model_acquisition_20261203.json); actual configuration/mapping probes: [preflight](../../experiments/phase3_semantic_preflight_20261203.json); [hardware/runtime](../../experiments/phase3_runtime_metadata_20261203.json). No evidence was sent to external model APIs.

## Hardware and execution choice

Observed Lenovo21VB, AMD Ryzen AI7 H450/8 physical cores/16 logical threads,33459724288 physical bytes (~31.16GiB),AMD Radeon860M integrated graphics. AdapterRAM reports512MiB; that is not proof of total available shared graphics memory. Installed PyTorch2.15.0+cpu reports CUDA unavailable; Transformers5.22.1. Roughly17GB RAM was available at preflight. C/D free-space observations are in the runtime receipt, not fixed capacity promises.

Use CPU,FP32,eager attention,8 threads,batch1,sequential model processes. No CUDA/ROCm/DirectML acceleration was tested or inferred from GPU/NPU marketing. Qwen uses the existing local Q4_K_M GGUF with explicit CPU-only inference; no extra LLM download. New HF weights total967320506 bytes; all candidate allowlisted assets total982089046 bytes. Original pinned cache is not edited.

## Exact candidates

| Candidate | Exact identity / artifact pin | License | Parameters | Verified context / tokenizer | Three-class contract |
|---|---|---|---:|---|---|
| Current NLI | `cross-encoder/nli-distilroberta-base` @ `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd` | Apache-2.0 |82,120,707 runtime trainable/model parameters|512 usable tokens;config positional embeddings514;RobertaTokenizer|index0 contradiction→Contradicted,1 entailment→Supported,2 neutral→Insufficient;premise first|
| DeBERTa | `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli` @ `6f5cf0a2b59cabb106aca4c287eed12e357e90eb` | MIT |184,424,451|config512;DebertaV2Tokenizer/SentencePiece assets;tokenizer max is sentinel,NOT a long-context guarantee|0 entailment,1 neutral,2 contradiction;premise first|
| Long-input candidate | `tasksource/ModernBERT-base-nli` @ `de4ab7e77845098b7fab7f6ab9d370ddff27b19c` | Apache-2.0 |149,607,171|**this checkpoint config2048**,NOT architecture-default8192;fast TokenizersBackend;tokenizer max is sentinel|0 entailment,1 neutral,2 contradiction;premise first|
| Local LLM | Ollama `qwen3.5:4b-q4_K_M`,digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04` | local model metadata declares Apache-2.0 |4,205,751,296 GGUF metadata|artifact declares262144;**benchmark deployment16384**,not a262k inference claim;GGUF `gpt2`/`qwen35` byte-BPE|schema verdict supported/contradicted/insufficient,confidence self-report,abstain,exact scoped evidence-ID/quote citations,reason;no external tools/world-knowledge substitution|

Primary sources (model usage/config,not proof of SOC accuracy): [current model card](https://huggingface.co/cross-encoder/nli-distilroberta-base/tree/b14d131f9d32668a5e6a982729b57ff6ed5dfcbd), [DeBERTa card/config](https://huggingface.co/MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli/tree/6f5cf0a2b59cabb106aca4c287eed12e357e90eb), [ModernBERT card/config](https://huggingface.co/tasksource/ModernBERT-base-nli/tree/de4ab7e77845098b7fab7f6ab9d370ddff27b19c), [Ollama Qwen family](https://ollama.com/library/qwen3.5), [Qwen upstream card](https://huggingface.co/Qwen/Qwen3.5-4B), [structured-output API](https://docs.ollama.com/capabilities/structured-outputs). Local GGUF identity is pinned by the actual Ollama artifact digest; its declared upstream relationship is **not an independently authenticated conversion lineage or exact HF-commit attestation**.

## Download and resource expectations

| Candidate | Exact main weight bytes | Additional transfer this phase | FP32 weight-only lower bound / planning estimate |
|---|---:|---|---|
| Current |328499560|0,already cached|~0.306GiB parameter tensors;plan2–4GiB process RAM incl PyTorch/tokenizer/source data|
| DeBERTa |368877646 FP16 safetensors on disk|380025162 bytes incl allowlisted config/tokenizer/card|cast FP32 at runtime:~0.687GiB parameters;plan3–6GiB RAM incl512-token activations/runtime/data|
| ModernBERT |598442860|602063884 bytes incl allowlisted assets|~0.557GiB parameter tensors;plan3–8GiB RAM at2048 eager attention;actual long inputs measured separately|
| Qwen4B |local package3324173934 bytes from catalog|0|quantized weights plus KV/recurrent cache/runtime;plan6–12GiB CPU RAM for this deployment;not a262k-memory estimate|

Planning ranges are **estimates**,not measured peaks or publisher guarantees. Expected dedicated CUDA VRAM use in this study is0 because all execution is CPU. GPU compatibility for general HF models exists via the documented PyTorch APIs,but no exact GPU memory/latency claim is made for this machine. Quantized Qwen runtime/KV overhead is not equivalent to4.2B×4-byte weights. Actual sampled RSS and Windows worker high-water measurements belong to the benchmark profiles;RSS sum is not system PSS and20ms sampling can miss brief peaks.

## Reproducibility / security requirements

- Preserve exact model/config/tokenizer revisions and downloaded SHA256s;verify safetensors upstream LFS digests and size. `main`,architecture names and tokenizer sentinel limits are not acceptable pins/caps.
- Load only local files,`trust_remote_code=False`,`use_safetensors=True`;do not load pickle weights or execute repository Python. ModernBERT runtime `reference_compile=False` and eager attention are recorded,not a weight/context modification.
- Validate label mapping against each model config;never reuse baseline index order for alternatives. All three actual wiring probes passed for each model;they are contract probes,not independent accuracy gold.
- Reserve the full hypothesis using actual tokenizer counts. Keep guarded verdict/abstention separate from raw truncated argmax diagnostics;never silently count a truncated premise as full retention.
- Keep incident/tenant/citations/provenance and exact source values bound to the request. Whole multi-event evidence must be evaluated jointly;no per-event entailment pooling. Original and compact differ in visible metadata,so representation effects are not necessarily pure token-shortening effects.
- Qwen gets source-only instructions and escaped untrusted JSON;no tools,network/filesystem API or operational command authority. Validate strict JSON,finite confidence,provided evidence IDs and exact quotes from the corresponding record. Quote validity is not support;all semantic verdicts require analyst review. Two actual contract probes do not prove general injection immunity.
- Temperature0/seed31/think=false,context16384/output384,8 CPU threads,local digest checked before/after. Confidence self-report and NLI softmax remain uncalibrated and are not numerically interchangeable. Capture model load time,per-call latency and scoped process/service memory;avoid memoized timing comparisons.
- V1 currently archives normalized Qwen verdict/confidence/citations/token usage and backend route reasons,not raw HTTP bodies/model-authored rationales. This limits retrospective invalid-response/explanation analysis;do not claim raw-output archival or tokenizer-offset retention for this LLM. Its token budget is conservatively bounded before the call and prompt usage is API-reported.
- Freeze model/input/metrics before inference/scoring. Use existing archives only as exposed diagnostics;new PDS records remain development-only/one lineage. No B selection/calibration or final RQ3 access. No new confidence threshold is calibrated on AI-authored or OOD references.
