# W5-07 synthetic final report and minimum analyst review surface

## Scope and research boundary

This deliverable renders the verified W5-03 S1, W5-04 S2, W5-05 operational inventory and W5-06 S3 archives. It is a synthetic engineering review packet, not a scored RQ2 run or an accepted real incident. The W2 source and acceptance records still show no owner-accepted PDS-01 pilots, no independent critical-fact gold, and no authorization for PDS-01 V0/V3 inference. The private PDS-01 dataset at `D:\ml-for-cs\egis-w2-backup\pds01\` was inspected only at the directory-metadata level for this task; no raw records, protected labels, or owner workflow files were read, changed or served.

The [report builder](../src/egis_soc/summarization/final_report.py) keeps S2/S3 final claims distinct from draft candidates. Each final claim carries its V3 S/C/I prediction, full verification trace, citation validity checks and separately reviewed citation support. Rejected or abstained draft claims remain visible with reasons and original traces. The packet includes scoped evidence/provenance, unadjudicated operational omission candidates, repair history, stop reason, uncertainties and a structured report whose claim sections contain only final claim IDs. Empty final reports and failed/missing S3 stages are explicit warnings; the builder does not promote S2 claims silently. The packet cannot score CFR, UCR or CSA without independent human judgments.

The [local review API](../src/egis_soc/summarization/review_api.py) and [view](../dashboard/w5_review.html) display the fixed synthetic packet and accept explicit note, correction, request-changes or approval actions. Review events are stored in a separate append-only, report-hash-bound JSONL log with UTC time and a hash chain. The report archive is never edited by an analyst action. The UI uses text nodes for evidence and trace content, avoiding execution of log text as HTML. The server binds to `127.0.0.1`, uses a one-session bearer token, serves only fixed routes, and requires the review log outside Git. Reviewer IDs are **self-attested**; the prototype does not authenticate a person, establish independent gold, or verify an approval as a formal research decision. An approval action requires a separate explicit checkbox and rationale; no stage or UI load auto-approves.

## Saved synthetic integration outcome

The current create-only [v2 archive](../experiments/w5_07_synthetic_final_v2/) is built from the unchanged verified W5 parents. It contains **0 final claims**, **1 S2 draft candidate** with V3 `insufficient` and S2 abstention, **1 unadjudicated operational omission candidate**, **2 review-queue items**, and **1 scoped synthetic evidence record**. S3 executed zero rounds and stopped `NO_REPAIR_PROPOSAL`. Four report warnings remain: empty final report, citation support unresolved, S2 claim review required and operational omission unadjudicated. The archive's `manifest.json` binds parent manifest hashes, report bytes, builder code and the review UI/API code. Its SHA-256 is `82c659f9ae92939a326dd2d3da32df0514d117b166a91e0813410f8f39523a68`. The earlier v1 archive was created before final-report/surface hardening and remains untouched; its current-code `--check` is expected to fail. Neither archive contains a human review action.

## Reproduce and review

Use the configured repository `.venv`, with `PYTHONPATH=src;scripts` and `PYTHONDONTWRITEBYTECODE=1`. The offline check verifies parent archives and exact report bytes without a generator or V3 call:

```powershell
$env:PYTHONPATH='src;scripts'
$env:PYTHONDONTWRITEBYTECODE='1'
& '.venv/Scripts/python.exe' scripts/w5_synthetic_final_report.py --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --check
```

For a local review session, first create a private directory outside this repository and pass it to the server. The server validates the fixed saved packet and parent manifest hashes before serving. Open the printed localhost URL, enter the printed token, then load the packet. Corrections and approvals are explicit actions; the reviewer must inspect the evidence and warnings. Do not treat this synthetic review log as human gold or an authenticated owner approval.

```powershell
New-Item -ItemType Directory -Path 'D:\ml-for-cs\egis-w5-review-private' -Force
& '.venv/Scripts/python.exe' scripts/w5_review_server.py --review-dir 'D:\ml-for-cs\egis-w5-review-private'
```

## Research guard audit

| Finding | Status | Evidence / remaining gate |
|---|---|---|
| S2/S3 identity and same incident/tenant evidence | PASS for synthetic packet | Parent archive verification, fixed fork hash and scoped report checks in the [builder](../src/egis_soc/summarization/final_report.py); W5-07 focused tests. |
| Supported versus Insufficient; citation validity versus support | PASS for synthetic packet | Current candidate remains Insufficient/abstained despite a valid in-scope citation. Both checks are displayed separately. |
| Generator/operational candidates used as gold | PASS: excluded | Packet is `NOT_GOLD`; operational candidate is unadjudicated; no CFR/UCR/CSA is scored. |
| PDS-01 rights, scope, human review, independent gold and held-out isolation | UNKNOWN / blocked for real evaluation | [W2 acceptance](./datasets/w2-final-acceptance-2026-10-28.md) and [completion attempt](./datasets/w2-completion-attempt-2026-10-31.md) retain 0 accepted pilots and no independent gold. No PDS-01 payload was used here. |
| Analyst identity and time savings | NOT ESTABLISHED | Local review IDs are self-attested; no observed analyst session or time measurement exists. |

## Validation and limitations

- Focused W5-07 tests cover empty and supported final reports, failed S3, uncited claims, foreign scope, archive create-only/hash checks, unauthorized API reads, explicit review actions, invalid approval and log tampering.
- Focused W5-07 **4/4**, W5 **46/46**, W3 **39/39**, W4 **25/25**, full offline **484/484**, archive create/`--check`, JavaScript syntax and actual localhost browser-load smoke all PASSED. The browser smoke displayed the warnings, one candidate, one omission, two review items and scoped evidence; `GET /api/reviews` returned an empty list, and no action was submitted.
- This is a fixed synthetic localhost view. It has no live SIEM connection, real-data access grant, authenticated analyst identity, observed review-time measurement, empirical time-saving claim, independent gold or confirmatory RQ2 result.
