# D-043 actual-model development resource profile

**One fresh PDS-01 S08 development run, 2026-12-03; NOT_GOLD.** Existing `w6_profiling.profile_stages` sampled the Python process tree every 5 ms around a create-only pinned Qwen/NLI run. The archive and receipt are private: `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/remediation-S08-v3-d043-profile-20261203-01/` and `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/d043-profile-S08-20261203-01.json`. The receipt pins the archive manifest, profiler source and runner source. The archived run/check and one profiling attempt succeeded.

| Measurement | S08 observed value | Boundary |
|---|---:|---|
| Profile wrapper end-to-end | 102.698 s | One run, includes Python overhead around runner |
| Runner wall time | 101.584 s | One actual-model incident |
| Scoped retrieval | .438 s | Runner timing |
| Cold Python NLI load | 30.835 s | Cold for this process; not cold Ollama load |
| S0 / S1 LLM inference calls | 33.809 / 32.988 s | Ollama call latency as recorded by runner |
| S2 claim-verification call-time sum | 2.136 s | Sum of claim calls; not phase wall time |
| Repair claim-verification call-time sum | 1.323 s | Sum of claim calls |
| Prompt / output tokens | 1,256 / 822 | Two generations together |
| Sampled peak Python process-tree RSS | 811,683,840 bytes (774.08 MiB) | 5 ms samples, child Python processes included |
| Point-observed Python process-tree RSS | 809,562,112 bytes | Runner point observation; not sampled peak |

Host receipt: Windows 11 build 26300, Python 3.14.7, psutil 7.2.2, AMD64 Family 26 Model 96, 16 logical CPUs, concurrency 1. Local Qwen `qwen3.5:4b-q4_K_M` and pinned NLI `cross-encoder/nli-distilroberta-base` were used. The separate pre-existing Ollama service is **excluded** from RSS. Ollama peak memory/GPU, cold versus warm Ollama loading, cost and system-wide peak are **NOT MEASURED**; a single run supplies no p95 or throughput estimate. The earlier synthetic worker peak is not an actual-model measurement.

A separate fresh S05 demonstration took 108.925 s runner wall time, .174 s retrieval, 21.181 s cold NLI load, 49.839/35.982 s S0/S1 inference, 1,318/842 input/output tokens and a 799,875,072-byte *point-observed* Python tree RSS. S05 is a different scenario and not pooled with S08 or the historical ten-run RQ2 stage sums. Reproduction commands and archive boundaries are in [demo instructions](d043-final-demo-and-reproduction-2026-12-03.md).
