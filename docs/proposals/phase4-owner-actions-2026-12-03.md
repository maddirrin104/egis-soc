# Phase 4 — consolidated owner actions (not an approval or review packet)

## Current owner-action session — simplified procedure, 2026-12-03

The owner's new Task 2 explicitly requests one prefilled draft; that supersedes
the older no-additional-template wording below. This is the SAME D-047 decision,
not another acquisition proposal or approval.

- Existing Blind10 validated by schema inspection: all10 labels remain blank;
  first unfinished item V4F-S03-002 presented source-first. Reply `Label: S/C/I;
  Reason: ...; Evidence: R1/R2, field and exact span`; add `Reviewer: ...` once
  with the actual identity/handle you confirm. Agent records real receipt UTC.
  Evidence IDs/spans go inside `owner_reason`, since the existing immutable-copy
  validator permits only owner_label/reviewer/actual_review_utc/owner_reason to
  change. No judgment has been authored by the agent.
- Read-only local checks: current account/SID verified and stored ONLY in the
  private draft; D has approximately224.45GiB free, C42.46GiB. C/D are partitions
  of the SAME physical NVMe, not separate backup media. No reserved directory or
  parent exists. File History registry presence is not proof of backup: no local
  FileHistory configuration directory was found; wbadmin inventory returned
  access-denied, not evidence of no backups. No elevation or ACL change performed.
- One private, exclusive-created [D-047 draft](../../../../egis-w2-backup/pds01/audit/d047-acquisition-draft-20261203-01.json),
  SHA256 `ced3a3d7bfe3fb21c10ae4f046a84efe2598355030c09ab9bd2c6e6233947f85`,
  contains verified source/script pins/local facts. Status DRAFT_NOT_APPROVED,
  approvalfalse; actual decision/approver/rights/retention/backup/independent
  preservation fields are null. This draft is not a custody or backup receipt.

### Minimum manual work remaining

1. Reply once with actual APPROVE acquisition-only or HOLD, custodian confirmation,
   real separate non-cloud backup medium/path, retention date, rights
   acknowledgement, actual approver and independent preservation location. No
   passwords/secrets. If no medium exists, say so; neither a directory on D nor
   a cloud-sync folder satisfies the current separate-backup requirement.
2. After that real decision, the agent can serialize the exact attributed final
   record with actual receipt UTC and give its hash. Owner must actually preserve
   the final record/hash independently (a second AI-created editable file is not
   independent preservation). One create-only copy/hash check can be supplied
   after the real destination is known; no hypothetical receipt is generated.
3. Once preservation and custody gates are satisfied, the agent prepares only
   the approved new restricted quarantine path and runs the EXISTING pinned
   acquisition script, without asking for the same approval again. It verifies
   size/MD5/localSHA256 and receipt, retains archive/receipt on the approved
   backup medium and reports actual verification. No extraction/inspection or
   source admission follows automatically.

This is the existing D-047/D-049 requirement and the owner's current Task2, not
a skill-imposed approval or independent scientific review requirement. Source
review/qualification and independent annotation remain separate later gates.

## First: continue the existing blind10, item by item

Use the [existing source-first worksheet](../../../../egis-w2-backup/pds01/development-experiments-v1/phase3-blind10-worksheet-20261203-01.md)
and [existing blank completed copy](../../../../egis-w2-backup/pds01/development-experiments-v1/phase3-blind10-completed-01.json).
No duplicate review packet has been generated. Original packet SHA256 remains
`70cfef316d23098a5abe778855ad8f55485277aacad3baa52e4cde5383c99196`.

In chat, item **V4F-S03-002** was displayed with the claim and decisive fields from
both records, without predictions/reference labels. Respond with your label,
reason/decisive span, actual reviewer and actual timezone-aware review time.
Uncertain items may remain blank. We will validate your actual judgment against
the immutable claim/evidence/order and then display the next item. **No judgment
has been supplied in this session; completion remains 0/10.**

- Supported: all factual parts supported by the scoped evidence together.
- Contradicted: direct opposing evidence for the same bound entity/event/time.
- Insufficient: missing, ambiguous or incomplete evidence; not contradiction.
- Citation validity is not support; process observations do not prove successful
  theft, attribution, universal coverage or causation by themselves.

The unchanged [validator](../../scripts/v4_phase2_review.py) requires a genuine
label, reason, identity and timezone-aware review time for each completed row;
incomplete packets return exit 2. It cannot authenticate identity or certify
semantic correctness. Owner review is development, not independent gold. Do not
open reference/model suggestion files before judgment. This blind10 is not the
Phase3-48 population; reviewing it does not review all 48 references.

## Second: real D-047 acquisition decision or HOLD

The complete source facts, exact decision content and PowerShell hash command
already exist in [D-049](d049-phase3-owner-actions-2026-12-03.md).
Do not create a second agent-authored approval template. The owner must actually
save and independently retain their attributed decision and return:

1. Actual decision record absolute path and SHA256; actual approver/UTC; explicit
   approve or HOLD and independently retained record/hash location.
2. Real custodian/account and protected access principals; actual non-cloud
   backup medium/location, actual retention end date, rights acknowledgement.
3. Acceptance of CC BY-NC-SA 4.0 noncommercial academic use, attribution/SA
   obligations and pending member/privacy review; no redistribution clearance.

Exact object: `russellmitchell_no-pcaps.zip`, 522084364 bytes, official MD5
`abb43a46c70939ad9f98669e3510d2b7`; expected upstream SHA256 unavailable.
Exact source URL and proposed reserved custody path remain those in D-049.
[Acquisition script](../../scripts/v4_ait_reserved_acquisition.ps1) SHA256 verified:
`98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f`.
Authorization is download/quarantine/size+MD5/SHA256/UTC/custody receipt only;
**no extraction, payload inspection, bundled-code execution, admission,
qualification, annotation, model access, calibration or OOD approval**.

This owner action is required by the owner's Phase4 Task7 and the existing
D-047/D-049 procedure, not an agent-created permission gate. Once valid scope
and custody evidence are supplied, execute the already authorized exact download
without requesting the same approval again. Do not infer approval from silence.
Current status: no approval record supplied, no download or custody receipt.

### Exact read-only checks for the real decision and custody

Custodian/account means the actual Windows account executing acquisition and
responsible for its protected copy, not an AI reviewer. Backup means a real,
separate owner-controlled non-cloud medium/location; a second directory on the
same disk is not an independent backup. Retention end is an actual calendar date
covering the intended research/review period, not an invented default. Independent
retention means the attributed decision and its digest are actually retained
outside this agent's editable workspace; it is not independent scientific review.
Independent source/gold reviewers must still be real separately assigned people.

Save a NEW decision record yourself, using the exact fields in D-049 (approve
or HOLD, approver/time, object/pins, actual custody/backup/retention, rights and
acquisition-only limits). Keep it outside Git; do not send passwords or secrets.
Then run the following read-only checks. They do not create a decision, alter
ACLs, download, extract or establish physical backup independence.

```powershell
$ErrorActionPreference = 'Stop'
$phase4Root = 'D:/ml-for-cs/project.worktrees/egis-soc-phase-4-v5-validation-and-ood'
$acquireScript = Join-Path $phase4Root 'scripts/v4_ait_reserved_acquisition.ps1'
$expectedScript = '98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f'
if ((Get-FileHash -LiteralPath $acquireScript -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedScript) {
    throw 'Acquisition script pin mismatch'
}
$actualDecision = Read-Host 'Absolute path of the NEW actual decision record you saved'
$actualDecision = (Resolve-Path -LiteralPath $actualDecision -ErrorAction Stop).Path
Get-FileHash -LiteralPath $actualDecision -Algorithm SHA256
$offlineDecisionCopy = Read-Host 'Absolute path of its actual separately retained offline copy'
if ([IO.Path]::GetFullPath($actualDecision) -ieq [IO.Path]::GetFullPath($offlineDecisionCopy)) {
    throw 'Decision and retained copy must be different files'
}
if ((Get-FileHash -LiteralPath $actualDecision -Algorithm SHA256).Hash -cne
    (Get-FileHash -LiteralPath $offlineDecisionCopy -Algorithm SHA256).Hash) {
    throw 'Independently retained decision copy mismatch'
}
$actualBackupDirectory = Read-Host 'Existing non-cloud backup directory on the actual separate medium'
Get-Item -LiteralPath $actualBackupDirectory -ErrorAction Stop | Select-Object FullName,Attributes
$reservedDirectory = 'D:/ml-for-cs/egis-environment-b-reserved/ait-lds-v2_1'
if (-not (Test-Path -LiteralPath $reservedDirectory -PathType Container)) {
    throw 'Reserved directory absent: create/protect only after the actual custody decision is accepted'
}
$cursor = Get-Item -LiteralPath $reservedDirectory -Force
while ($null -ne $cursor) {
    if ($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked custody path' }
    $cursor = $cursor.Parent
}
$custodianSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowedSids = @($custodianSid, 'S-1-5-18', 'S-1-5-32-544')
$reservedAcl = Get-Acl -LiteralPath $reservedDirectory
if (-not $reservedAcl.AreAccessRulesProtected) { throw 'Reserved ACL must disable inheritance' }
foreach ($rule in $reservedAcl.Access) {
    $principalSid = $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
    if ($rule.AccessControlType -eq 'Allow' -and $principalSid -notin $allowedSids) { throw 'Broad custody ACL' }
}
if (Test-Path -LiteralPath (Join-Path $reservedDirectory 'russellmitchell_no-pcaps.zip')) {
    throw 'Archive already exists: inspect receipt metadata only; never overwrite a partial or complete object'
}
```

Return the actual decision path/hash and custody/backup/retention facts (or HOLD).
We will validate scope and independently retained record under D-047 and execute
the existing pinned script only when satisfied. Missing directory is currently
expected, not a download failure. Backup existence/hash does not verify that a
drive is physically offline/non-cloud; the custodian must attest and retain it.

## Third: choose actual people and eligible sources, not more AI cohorts

Provide a source reviewer/custodian and independent annotators/adjudicator;
identify actual unused A original runs/templates with source/provenance evidence.
Review the proposed [fair benchmark/calibration design](d050-phase4-validation-design-2026-12-03.md).
Its sample-size floors and calibration/grounding experiments are proposals, not
accepted methods. A concrete population and approved split are prerequisites.

Priority order: actual blind10 judgments → D-047 decision/custody → bounded
inspection authorization → source/admission/independence dossier → independent
annotation and unused A → approved calibration/method/splits → sealed execution.
Independent work (candidate hash checks, archived diagnostics, adapter safety
tests) has been completed without advancing these human/source gates.

No V6, NLI replacement, UI/API work, AI-authored cohort, policy tuning or real
OOD evaluation is authorized by this packet. The adapter is preparation, not an
approval and not proof of source independence. See the [Phase4 report](../phase4-validation-status-2026-12-03.md).
