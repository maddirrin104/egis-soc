# EGIS-SOC — Homelab engineering handoff v1

**Preparation only.** Không kết nối Splunk/SOC, không mở port, không đổi Ollama,
credentials, default runtime hoặc preview API. Candidate dưới đây chỉ để offline
review; không chuyển sang operational acceptance bằng dữ liệu PDS known-case.

## Artifact và entry points

- Proposed backend: `d03-r2` opt-in, frozen compact input → pinned ModernBERT
  float32 CLS → D03 LogisticRegression S/C/I → R2 typed fusion, uncalibrated,
  pending analyst review. Rollback comparison: original `v6-structured` config
  **unchanged**, không route production sang R2. R1/R2 không thay official V3/S3.
- [Config matrix](../configs/final-reliability-development-v1.json)
  `a39a60fef1a10dfacdd36852aabaa3e06b4b0550bbf2f07ee075a687192ce0c4`,
  [source lock](../experiments/final-reliability-development-lock-v1.json)
  `9062047f1f7928fa64498f12edc7d31df72bde6616837d3a84a0ae09e16147c9`.
  [Pinned offline pipeline](../configs/engineering-preview-structured-20261205.json)
  `ea3f440875d72f22ff1d28dd804a6cf4c7106d99c64ca858c46e81a224c583a4`.
- [Model/tokenizer lock](../experiments/phase4_v5_candidate_lock_20261203.json):
  `tasksource/ModernBERT-base-nli@de4ab7e77845098b7fab7f6ab9d370ddff27b19c`,
  weights `86c32c52ce38b8f26e028ca959b06daee3a5f3f6947c63258bc8695dde88a465`,
  tokenizer `05c5c40d6a7c23400de4486f6cb365b9a858de6da81bdcbfe1aff016d2a2cc23`;
  D03 head `bc65338bd40849987e26ed6c5168b940511990747a0be3d4fbf0929d9383feeb`;
  Qwen `qwen3.5:4b-q4_K_M` digest
  `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`.
- [Offline CLI](../scripts/final_reliability.py) binds digest and runs actual
  local-only models; canonical admission still separate. Keep
  [engineering preview API](../api/engineering_preview.py) and
  [dashboard](../dashboard/engineering_preview.py) synthetic-only; do **not**
  feed raw exports here. Consume sealed PDS reports offline and expose
  `display_state`/proof provenance in any new dedicated authorized surface.
  Semantic S is a hypothesis, never a confirmed incident fact or automatic admission.

## Before the first actual integration

1. Owner verifies Ollama bind and ingress firewall on the target. This host
   observed `[::]:11434` on 2026-12-06; not a loopback-only listener. Offline
   inference client uses loopback with no proxy or redirect. Do not authorize a
   pilot bind until externally unreachable and local service identity/model
   digest checks pass. API/UI loopback and authenticated analyst only.
2. Reuse [Splunk read-only transport](../src/egis_soc/w8_splunk.py) only for
   a designated host/index/sensor and half-open UTC window, authorized exact
   membership/tenant mapping first. Initial pilot proposed cap: one request,
   15s timeout, 50 events, 1 MB response, 15-minute UTC window. Connector
   already enforces timeout/count/bytes and configured index allowlist. Today it
   does **not** enforce tenant, exact host allowlist, window width, or arbitrary
   Sysmon scopes; add bounded caller-side validation and disable redirects in
   pinned TLS opener before live authorization. Existing source filter is
   `XmlWinEventLog`, event codes 4624/4625/1; reject unsupported schemas.
3. Use HTTPS with verified hostname and approved CA (dedicated trusted context
   for private CA), no insecure override and no cross-host redirect. Inject
   least-privilege read-only token via OS secret store/process environment; no
   tokens in URLs/CLI/logs/report/Git. Verify server denies non-allowlisted
   indexes and all writes. No access to live SOC until owner authorizes actual
   bounded deployment, not just documentation.
4. Preserve immutable raw hash, locator, original clock and resource caps.
   Canonical scope acceptance precedes retrieval (top 3), generation (6 claims,
   16,384 context, 1,536 output, 180s request timeout), D03 (2,048 tokens, no
   truncation), and maximum 2 repair attempts. D03 in-process inference has a
   token cap, not a hard per-call watchdog; a supervised worker with finite
   end-to-end deadline and fail-closed cancel is required for integration.
   Report analyst-only; no action, closure, remediation or write-back.
5. Refuse unknown source, ambiguity, foreign tenant/incident, missing
   provenance, unsupported format, TLS/auth errors, timeout, model/hash drift
   and resource violation. Do not produce an accepted report from partial
   outputs. Retain redacted local error receipt; display failed/pending as such.
   Sample target-hardware worker/Ollama/API/UI memory and cold/warm latency
   under isolated load; existing offline samples are not a deployment SLA.

**Kill switch / rollback:** Keep connector `enabled=False` by default. On a
violation terminate the dedicated worker, disable the read-only connector and
revoke the pilot token via owner; preserve private receipts and stop report
export. Roll back to the unchanged offline Structured preview config for
synthetic/offline runs only; no automated fallback on live data. Re-enable
pilot only after reviewing the failure and replaying isolated boundary tests.

Details and historical baseline: [Pre-homelab checklist](pre-homelab-pilot-and-collection-2026-12-05.md).
