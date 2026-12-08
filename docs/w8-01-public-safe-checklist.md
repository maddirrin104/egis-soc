# W8-01 public-safe package review checklist

This checklist is **not** a publication approval or evidence that a release is safe. A human owner must inspect an exact staged diff and artifact inventory before any external publication.

| Check | Current W8-01 finding |
| --- | --- |
| Public source scope | W8 synthetic source, fixtures, tests, docs and create-only archive are candidates; W1–W7 dirty source requires path-by-path owner review. |
| Private raw data | Exclude ignored `data/raw/`, `data/private/`, private normalized/export roots, real telemetry and private Splunk credentials. No such content is intentionally included in W8 synthetic artifacts. |
| Review storage | Keep authenticated report snapshots and audit logs outside Git in a user-restricted directory. They are operational review records, not evaluation gold. |
| Sealed evaluation | Exclude split IDs, held-out A/B/OOD labels, final evaluation fixtures, protected metric inputs and any unsealed test material. W8 does not need them. |
| Credentials | Never stage `.env`, bearer tokens, password hashes from a live setup, `.pem` or `.key`. `.env.example` contains blank values only. |
| Source rights | W2 source/rights and custody decisions remain separate; synthetic fixtures do not grant redistribution rights for real datasets. |
| Archives | Verify current create-only manifests; historical archives may fail a current-code check after later source edits without being corrupt. Do not replace them. |
| Research claims | Mark W8 demo as synthetic engineering; no Macro-F1, CFR, UCR, CSA, confidence interval, annotation agreement or OOD result is available. |
| Release action | NOT RUN: no clean release checkout, dependency reinstall, exact staged-public-content scan, owner approval, push or external publication. |

Before release, the owner should build an exact allowlist, verify file bytes and licenses, scan the staged content for secrets/PII/raw records, reproduce the offline demo in a clean environment, and record a separate approval. Do not bulk-stage this dirty worktree.
