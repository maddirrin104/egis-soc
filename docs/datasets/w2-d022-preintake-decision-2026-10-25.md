# D-022 Host-first pre-intake decision — 2026-10-25

**Decision:** The revised Host-first *procedure* is **READY FOR OWNER APPROVAL**
as a reviewable proposal. It is **NOT READY TO EXECUTE**. No `PrepareStage`,
download, `Intake`, live ACL/SACL change, Security-policy change or raw-data read
was performed in this review. No source-specific Environment A approval exists.

## Custody gate matrix

| Gate | Required evidence | Inspected evidence and verdict | Exact missing action |
| --- | --- | --- | --- |
| Existing raw/private root DACL | Owner SID; only owner, SYSTEM and Administrators Allow; protected DACL | **PASS, roots only.** Fresh read-only `Get-Acl` on both roots shows owner SID ending `-1003`, three Allow SIDs and DACL protection. | Verify all current descendants against the owner-held exact backup; root checks cannot certify 33 objects. |
| Original 33-object backup and independent head | Exact `BackupPath`, matching `HeadPath`, separately preserved manifest SHA-256; current `AuditVerify` | **NOT VERIFIED here.** Prior owner-reported D/E/F PASS is documented, but the exact paths/head were not supplied and this token cannot read SACLs. | Owner supplies exact paths/head and runs the read-only checks below elevated. |
| File System policy, all-object SACL and 4663 | Current Success/Failure flags, `AuditVerify` on all objects, matching exact owner WriteData 4663 | **NOT VERIFIED here.** Previous owner-reported PASS is retained; local `auditpol /get` returned 1314 and `Get-Acl -Audit` raised `PrivilegeNotHeldException`. | Owner rechecks policy/SACL and retains sanitized matching 4663 evidence. |
| Receipt chain and latest independent head | Exact receipt/head paths, current externally pinned SHA-256, `Verify` PASS | **NOT VERIFIED current.** Prior owner-reported Verify through RecordId 219703, four batches, head `0c2c62e45665f6d1961cb33eea181ada58f28f84448c03742b07f5c39eeb8c2c`, was inspected in context; no current paths/head or live read were available. | Owner provides exact paths/latest independent head and reruns `Verify`. A historical head is not presumed current. |
| Security-log capacity and two edges | Two UTC metadata samples spanning the chosen capture interval, oldest/newest IDs and times, successful Capture/Verify across that interval | **NOT VERIFIED.** Historical report says enabled 20 MiB Circular log; local `Get-WinEvent -ListLog Security` was unauthorized. No numeric approved interval or two comparable samples were found. | Owner measures the proposed interval with the commands below, captures before relevant oldest ID passes the previous receipt's last ID, pins and verifies the new head. |
| Independent effective denial and 4656 | Approved independent token/actual SID, exact disposable probe, denied ReadData, matching 4656 Failure and UTC window | **NOT VERIFIED.** No approved independent token was found in repository records; DACL configuration and 4663 success do not prove denial. | Owner names an existing approved token and explicitly scopes one non-destructive test, or retains NOT VERIFIED. Do not create/borrow an account. |
| New-object intake code | Exact D-022 allowlist, confinement, no overwrite, inherited owner/DACL/SACL, pinned size/blob/new SHA, fresh old-plus-one checkpoint, retain-on-failure | **PASS for static/disposable checks only.** Revised script parsed with 0 errors and disposable SelfTest passed 21 checks. Real OS symlink creation and live fresh-file behavior remain NOT VERIFIED. | Owner reviews the new exact script hash and decides approval; live checks are performed only after the above gates. |

The current [intake script](../../scripts/w2_owner_artifact_intake.ps1) SHA-256
is `D2C8FE8C2BF703B0FA36928FD14384BCF064D285B5D579115C2235747372BC86`.
The narrow revision compares old objects' `OwnerSid`, full `Sddl`, DACL/SACL
protection and payload metadata across the fresh checkpoint, and enforces a
Host-before-Zeek prior-inventory order. The disposable trial rejected each
old-descriptor drift. A previous trial in this review initially failed because
PowerShell reserves `$Host`; the variable was corrected and the final trial
passed 21 checks with exact temporary cleanup. This revision has **not** been
approved or used live by the owner.

## Short owner sequence — no acquisition commands

Run these only in the confirmed owner's elevated Windows PowerShell 5.1
session. Replace the owner-held values from the actual protected records;
never guess or send raw telemetry. The guard stops on placeholders. The
`AuditVerify` and receipt `Verify` phases are read-only but inspect protected
metadata and hashes. Preserve sanitized outputs under owner control.

```powershell
$repo = 'D:\ml-for-cs\project'
$custody = Join-Path $repo 'scripts\w2_owner_custody.ps1'
$collector = Join-Path $repo 'scripts\w2_security_audit_receipts.ps1'
$intake = Join-Path $repo 'scripts\w2_owner_artifact_intake.ps1'
$expectedIntakeSha = 'D2C8FE8C2BF703B0FA36928FD14384BCF064D285B5D579115C2235747372BC86'
if ((Get-FileHash -LiteralPath $intake -Algorithm SHA256).Hash -cne $expectedIntakeSha) {
    throw 'Reviewed intake script bytes changed; stop.'
}
$oldBackup = '<exact owner-held original 33-object BackupPath>'
$oldHead = '<exact matching original HeadPath>'
$oldHeadSha = '<independently preserved original manifest SHA-256>'
$receipt = '<exact owner-held EGIS-W2-audit-receipts path>'
$receiptHead = '<exact matching EGIS-W2-audit-head path>'
$receiptSha = '<latest independently preserved receipt head SHA-256>'
if (@($oldBackup,$oldHead,$oldHeadSha,$receipt,$receiptHead,$receiptSha) |
    Where-Object { $_ -like '<*' }) { throw 'Enter all exact owner-held values; stop.' }
if ((Get-Content -LiteralPath (Join-Path $oldHead 'manifest.sha256') -Raw).Trim() -ine
    $oldHeadSha) { throw 'Original backup head differs from external record; stop.' }
& $custody -Phase AuditVerify -BackupPath $oldBackup -HeadPath $oldHead
if (-not $?) { throw 'Current 33-object owner/SACL inventory NOT VERIFIED; stop.' }
& $collector -Phase Verify -ReceiptPath $receipt -HeadPath $receiptHead -ExpectedHeadHash $receiptSha
if (-not $?) { throw 'Current receipt integrity NOT VERIFIED; stop.' }
& auditpol.exe /get '/subcategory:File System'
if ($LASTEXITCODE -ne 0) { throw 'File System policy NOT VERIFIED; stop.' }
```

For **each** of two metadata-only Security-log samples, run the following
unchanged block. Record both UTC times, log size/mode and oldest/newest IDs
and event times in protected owner custody. The second sample must occur after
the owner's *actual chosen* capture interval; none has been approved or
measured in the available records.

```powershell
$log = Get-WinEvent -ListLog Security -ErrorAction Stop
$oldest = Get-WinEvent -LogName Security -Oldest -MaxEvents 1 -ErrorAction Stop
$newest = Get-WinEvent -LogName Security -MaxEvents 1 -ErrorAction Stop
[pscustomobject]@{
    SampledUtc = [DateTime]::UtcNow.ToString('o')
    Enabled = $log.IsEnabled
    MaxBytes = $log.MaximumSizeInBytes
    Mode = $log.LogMode
    OldestRecordId = $oldest.RecordId
    OldestUtc = $oldest.TimeCreated.ToUniversalTime().ToString('o')
    NewestRecordId = $newest.RecordId
    NewestUtc = $newest.TimeCreated.ToUniversalTime().ToString('o')
}
```

Before the second sample's oldest ID exceeds the previous receipt's last ID
plus one, the owner must run the already approved [collector](../../scripts/w2_security_audit_receipts.ps1)
`Capture` with the **current independently preserved** head, preserve the
printed new head separately, then run `Verify` with that exact new head.
Compare actual sample times and ID progression with the successful
Capture/Verify interval. A gap, log clear, missing head, wrapped interval or
unknown elapsed time leaves sustained retention **NOT VERIFIED**. Do not
select a capture cadence from the historical 20 MiB size alone.

After the first sample and before rollover, the owner may execute the
already-approved collector cycle below. `Capture` creates protected metadata
receipts; it does not change Security-log policy or raw artifacts. Stop if the
previous head is not independently pinned. Copy the new head from actual
`CAPTURE PASS` output into a separate owner-held offline record **before**
entering it for `Verify`; do not auto-copy an untrusted value from the same
receipt directory.

```powershell
if ($receiptSha -like '<*') { throw 'Current external receipt head missing; stop.' }
& $collector -Phase Capture -ReceiptPath $receipt -HeadPath $receiptHead -ExpectedHeadHash $receiptSha
if (-not $?) { throw 'Receipt capture failed or log wrapped; stop.' }
$newReceiptSha = '<new head independently preserved from CAPTURE PASS>'
if ($newReceiptSha -like '<*') { throw 'Preserve the new head externally first; stop.' }
& $collector -Phase Verify -ReceiptPath $receipt -HeadPath $receiptHead -ExpectedHeadHash $newReceiptSha
if (-not $?) { throw 'New receipt head integrity NOT VERIFIED; stop.' }
```

If an independent token exists, the minimal owner approval request is:
"Approve one bounded ReadData attempt under the existing independent token
(actual SID to be recorded) against owner-created disposable probes at the two
exact raw/private paths in the [Phase G plan](w2-preingestion-owner-action-plan-2026-10-24.md),
with UTC start/end, no account creation, no raw evidence access, owner query
for matching denied 4656 Failure, and exact probe cleanup." Until that
decision and an actual denied event exist, report **NOT VERIFIED**.

## Approval and source feasibility

**Submit for owner approval:** the revised **Host-first** script hash above,
literal Host destination, protected local stage, inherited ACL/SACL checks,
size/Git blob/local SHA, fresh metadata-only backup and external head,
matching 4663 receipt and retain-on-failure behavior. Do not treat the
`-OwnerApprovedNewObjectProcedure` switch as written approval. The script
will reject Zeek unless the verified previous inventory already contains
Host. After an approved Host intake, owner must pin its fresh backup/head and
complete the separate source-registry `acquisition_only` transition and
verification before planning Zeek. No source-specific A use follows.

The [15-unit source screen](w2-recovery-acceptance-2026-10-23.md) records two
privately acquired O5 ZIP **artifacts**, one suspected O5 collection window,
zero independently verified distinct original runs or reviewed incident
boundaries, and **0/10** QA-accepted real pilots. LSASS 01 Host/Zeek are
approved for private acquisition only and remain unacquired. The other
screens require separate exact-artifact private rights/acquisition decisions
and later source-specific A decisions. Nothing in current metadata proves
that ten independent incidents are available.
