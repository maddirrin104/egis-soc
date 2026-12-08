# OWNER/CUSTODIAN EXECUTION ONLY, after exact source/custody approval.
# This flag/hash is not authentication and does not grant source admission.
[CmdletBinding()]
param(
    [switch]$OwnerApprovedPrivateAcquisition,
    [Parameter(Mandatory=$true)][string]$DecisionRecord,
    [Parameter(Mandatory=$true)][string]$ExpectedDecisionSha256,
    [string]$CustodyDirectory='D:\ml-for-cs\egis-environment-b-reserved\ait-lds-v2_1'
)
$ErrorActionPreference='Stop'
if (-not $OwnerApprovedPrivateAcquisition) { throw 'Explicit owner source/custody approval required; not granted by this script.' }
if ($ExpectedDecisionSha256 -notmatch '^[a-f0-9]{64}$' -or
    (Get-FileHash -LiteralPath $DecisionRecord -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedDecisionSha256) {
    throw 'Actual independently retained owner decision record hash required.'
}
$resolved=[IO.Path]::GetFullPath((Resolve-Path -LiteralPath $CustodyDirectory).Path)
if ($resolved -cne 'D:\ml-for-cs\egis-environment-b-reserved\ait-lds-v2_1') { throw 'This proposal binds the exact reserved destination only.' }
$cursor=Get-Item -LiteralPath $resolved -Force
while ($null -ne $cursor) {
    if ($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse/junction custody forbidden.' }
    $cursor=$cursor.Parent
}
$ownerSid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowed=@($ownerSid,'S-1-5-18','S-1-5-32-544')
$acl=Get-Acl -LiteralPath $resolved
if (-not $acl.AreAccessRulesProtected) { throw 'Custody directory must have protected owner/custodian-only ACL before download.' }
foreach ($rule in $acl.Access) {
    $sid=$rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
    if ($rule.AccessControlType -eq 'Allow' -and $sid -notin $allowed) { throw 'Unexpected read/write principal in reserved custody ACL.' }
}
Add-Type -AssemblyName System.Net.Http
$uri='https://zenodo.org/api/records/19483937/files/russellmitchell_no-pcaps.zip/content'
$destination=Join-Path $resolved 'russellmitchell_no-pcaps.zip'
# CreateNew is atomic; a previous partial or complete object is never replaced.
$file=[IO.FileStream]::new($destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
$client=[Net.Http.HttpClient]::new()
$client.Timeout=[TimeSpan]::FromMinutes(30)
$startUtc=[DateTimeOffset]::UtcNow.ToString('o')
try {
    $response=$client.GetAsync($uri,[Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
    $response.EnsureSuccessStatusCode() | Out-Null
    $sourceStream=$response.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
    try { $sourceStream.CopyTo($file); $file.Flush($true) } finally { $sourceStream.Dispose(); $response.Dispose() }
} finally { $file.Dispose(); $client.Dispose() }
if ((Get-Item -LiteralPath $destination).Length -ne 522084364 -or
    (Get-FileHash -LiteralPath $destination -Algorithm MD5).Hash.ToLowerInvariant() -cne 'abb43a46c70939ad9f98669e3510d2b7') {
    throw 'Integrity mismatch: retain downloaded object quarantined; do not extract/admit or overwrite.'
}
$sha=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
$receipt=[ordered]@{scope='RESERVED_EXTERNAL_SOURCE_LOCAL_CUSTODY_NOT_SEALED_OR_ADMITTED';uri=$uri;
    file=$destination;bytes=522084364;md5='abb43a46c70939ad9f98669e3510d2b7';sha256=$sha;
    observed_start_utc=$startUtc;observed_finish_utc=[DateTimeOffset]::UtcNow.ToString('o');
    actor_sid=$ownerSid;owner_decision_record_sha256=$ExpectedDecisionSha256;
    independent_offline_backup='NOT VERIFIED';model_development_access='FORBIDDEN';source_admission=$false}
$receiptPath=Join-Path $resolved ('acquisition-'+[DateTimeOffset]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ')+'.json')
$bytes=[Text.UTF8Encoding]::new($false).GetBytes(($receipt | ConvertTo-Json -Depth 5))
$receiptStream=[IO.FileStream]::new($receiptPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try { $receiptStream.Write($bytes,0,$bytes.Length); $receiptStream.Flush($true) } finally { $receiptStream.Dispose() }
Write-Output "DOWNLOADED_QUARANTINED_NOT_ADMITTED sha256=$sha receipt=$receiptPath"
# No extraction, bundled-code execution, normalization, labels or model calls.
