# Phase 3 — owner actions, not an approval record

The current task authorizes additive A-development model research/experiments. It does **not** approve AIT download/custody, source admission, independent qualification or an OOD method amendment. No human judgment is supplied by this document.

## Blind10 — review now

- [Readable source-first worksheet](../../../egis-w2-backup/pds01/development-experiments-v1/phase3-blind10-worksheet-20261203-01.md).
- [Completed-copy template, all answers blank](../../../egis-w2-backup/pds01/development-experiments-v1/phase3-blind10-completed-01.json).
- [Original immutable packet](../../../egis-w2-backup/pds01/development-experiments-v1/v4-owner-source-review-20261203-02.json), SHA256 `70cfef316d23098a5abe778855ad8f55485277aacad3baa52e4cde5383c99196`.

Read each full claim and both scoped records **before** consulting machine suggestions. For each item enter your actual `owner_label`, `reviewer`, timezone-aware `actual_review_utc`, and `owner_reason` naming the decisive field/span and uncertainties. Do not change claim text, IDs, record values, ordering or packet metadata.

Supported requires all asserted facts. Contradicted needs direct opposing evidence about the same entity/event. Missing evidence is Insufficient. Process creation does not establish attacker identity, successful theft, causality or universal coverage. A valid citation alone is not support. If unsure, leave the item blank and explain uncertainty in your reply rather than invent a label.

```powershell
$env:PYTHONPATH='src;scripts;tests'
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -B scripts/v4_phase2_review.py `
  --packet 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/v4-owner-source-review-20261203-02.json' `
  --packet-sha256 '70cfef316d23098a5abe778855ad8f55485277aacad3baa52e4cde5383c99196' `
  --completed 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/phase3-blind10-completed-01.json' `
  --output 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/phase3-owner-review-receipt-01.json'
```

The validator is unchanged: incomplete review returns2; invalid immutable changes are rejected. It cannot authenticate reviewer identity. This is owner-reviewed development, **not independent gold**, and only covers these ten archived36 items—not the Phase2/Phase3 population. New48 references still need their own source-first human review; a one-line acceptance cannot supply48 judgments.

## D-047 — create a real decision record, then execute only its approved scope

There is no new AIT approval in the current conversation. Reuse [the exact acquisition identity/script/procedure](d048-phase2-owner-actions-2026-12-03.md#3-exact-ait-acquisition-decision--ready-for-approval-not-executed); metadata was verified earlier today and is not screened again without a change or ready execution decision.

1. Choose a private location you control for the **actual decision record**, separate from the repository and reserved payload. Choose the real custodian/account, non-cloud backup medium/location and retention end date.
2. Manually save a NEW record with your actual decision: approve or HOLD. Include the source URL, archive/size/checksum, reviewed script SHA, exact custody path, acquisition-only limits below, your custodian/backup/retention and rights decision, your actual identity and real UTC. Record uncertainty rather than asserting missing evidence. This document itself is only a proposal, never that record.
3. Compute its SHA256 and independently retain the actual record/hash (for example on the owner-controlled separate offline medium you actually have). Do not backdate a decision or treat a second agent-written copy as independent retention. This is prospective acquisition authorization, not historical continuity or independent gold.
4. Return the actual record path/hash and chosen custody details, or say HOLD. When that authorization is valid, the agent can prepare only the approved new protected directory and execute the **existing pinned script**, without another request for the same approved download.

To compute the hash after **you** have saved the actual record:

```powershell
$actualDecision = Read-Host 'Absolute path of the actual decision record you just saved'
Get-FileHash -LiteralPath $actualDecision -Algorithm SHA256
```

Exact decision content to identify (these are source facts, not a supplied approval):

| Field | Required value / owner-supplied information |
|---|---|
| Source | `https://zenodo.org/api/records/19483937/files/russellmitchell_no-pcaps.zip/content` |
| Archive | `russellmitchell_no-pcaps.zip`;522084364 bytes |
| Official checksum | MD5 `abb43a46c70939ad9f98669e3510d2b7`;expected upstream SHA256 unavailable |
| Reviewed script SHA256 | `98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f` |
| Custody target | `D:/ml-for-cs/egis-environment-b-reserved/ait-lds-v2_1/russellmitchell_no-pcaps.zip` |
| Custodian / access | YOUR actual account; protected directory allowing only executing custodian SID,SYSTEM,Administrators; same account is not sealed independence |
| Backup / retention | YOUR real non-cloud destination/medium and retention date,not a hypothetical backup |
| Rights decision | YOUR acceptance of CC BY-NC-SA4.0 noncommercial academic purpose,attribution/SA obligations,subject to later member/privacy review;no redistribution clearance inferred |
| Authorization limits | Download/quarantine,verify size/MD5,compute real SHA256/UTC,custody receipt only;NO extraction,bundled code,admission,qualification,annotation,model access,development/calibration or OOD approval |
| Approver / actual UTC / decision | YOUR actual attributed decision,not AI-filled placeholders |

The unchanged script requires a pre-existing protected destination, exact script/decision pins, exclusive-create archive and real integrity receipt. A failed or partial object is retained quarantined, never overwritten. A real backup/receipt must then be retained on the approved medium. No custody receipt is invented before download.

This approval is required by **Phase3 Task6 and the existing D-047 procedure**, not by a new skill-imposed or automatic-review escalation. Source inspection/admission/independence and later OOD gates remain separate; approval to download does not approve them.

## OOD / calibration gates that actually remain

- Name an independent source reviewer/custodian and annotators/adjudicator; provide source/run/template/lineage evidence and an unused independent Environment A test. PDS development is not unused A test.
- After acquisition, separately authorize a bounded private inspection scope before any ZIP member/config/privacy/overlap inspection. No B payload may enter model selection, rules or calibration.
- Independent S/C/I and critical-fact annotation, comparable A/B claim/evidence construction, source/split/method/config/calibration locks and custodian release precede official RQ3. Existing runner readiness is not authorization.
- [Existing E-OOD-01 proposal](d046-d047-v4-ood-owner-packet-2026-12-03.md#4-d-047-proposed-bounded-exploratory-ood-addendum--not-approved) remains proposed. It needs a concrete admitted population/reference contract,explicit bounded approval and no-B-tuning rule; owner-reviewed exploratory references are not independent gold and incompatible populations require drop=NA. No source or methodological gate is waived here.
