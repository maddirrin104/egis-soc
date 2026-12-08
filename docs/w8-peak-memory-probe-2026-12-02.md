# Synthetic W8 process high-water probe

This additive Windows probe runs the existing two-case W8 synthetic archive creator in a fresh Python worker for each repetition. It reads Windows `peak_wset` from that worker after archive creation and before integrity replay. The metric is **peak working set for one worker process from startup through create**. It is not a simultaneous process-tree peak, total machine RAM, GPU/VRAM, Ollama service memory, or actual model inference memory.

## Run and reproduce

From the repository root in PowerShell with the tested Python 3.14.7 environment:

```powershell
$env:PYTHONPATH = '.;src;scripts'
& .\.venv\Scripts\python.exe -B scripts/w8_peak_probe.py --output experiments/w8_peak_probe_20261202_02 --check
```

For a new measurement use a **new** output directory, for example:

```powershell
$env:PYTHONPATH = '.;src;scripts'
& .\.venv\Scripts\python.exe -B scripts/w8_peak_probe.py --output experiments/w8_peak_probe_new_01 --runs 5
& .\.venv\Scripts\python.exe -B scripts/w8_peak_probe.py --output experiments/w8_peak_probe_new_01 --check
```

The script refuses an existing target. Each worker writes a W8 synthetic report archive, its own measurement receipt and a log. The parent records exact receipt hashes and descriptive aggregate values. `--check` validates the current probe code hash, exact file set, receipts, aggregates and every W8 archive against its source and fixture pins. The output is a local integrity record, not a signed custody proof.

## Observed result, 2026-12-02

The final five-worker [summary](../experiments/w8_peak_probe_20261202_02/summary.json) was created and checked with native exit 0. `max_worker_peak_working_set_bytes = 42,360,832` (40.40 MiB). Two-case archive creation wall-time p50 = 31.3796 ms and p95 = 38.1023 ms. These timings exclude interpreter startup/imports and the subsequent archive integrity replay; the peak includes interpreter startup/imports through archive creation. Five observations are descriptive and do not establish a production p95 or 4/8/12 GB model fit. Token counts, model load, local inference cost, Ollama memory, energy and live end-to-end latency are **NOT MEASURED** here.

An earlier create-only `_01` probe archive was produced before final checker hardening. It remains preserved as a superseded local diagnostic; the current source hash intentionally binds the final `_02` archive. No historical W6 output or released source was modified. The existing W6 sampled RSS value remains a sampled value despite its old field name; this separate probe provides an OS high-water measurement for the narrower synthetic worker scope.
