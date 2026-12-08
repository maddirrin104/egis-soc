#requires -Version 5.1
<#
Collect only process-creation telemetry from benign, uniquely tagged processes.
Run on an already instrumented, authorized disposable Windows guest, never on
the development host or SOC. This script does not change instrumentation.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.-]{2,63}$')][string]$EnvironmentId,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.-]{2,63}$')][string]$AuthorizationId,
    [Parameter(Mandatory)][string]$PrivateOutput,
    [Parameter(Mandatory)][switch]$AuthorizedOfflineDisposableGuest
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not $AuthorizedOfflineDisposableGuest) { throw 'Authorized disposable offline guest is required.' }
if (Get-NetAdapter | Where-Object Status -eq 'Up') { throw 'Disconnect/disable all guest network adapters before collection.' }
if (-not (Get-WinEvent -ListLog Security).IsEnabled) { throw 'Security log must already be enabled.' }
$settings = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Audit'
if ($settings.ProcessCreationIncludeCmdLine_Enabled -ne 1) { throw 'Command-line auditing must already be enabled.' }
$last = Get-WinEvent -LogName Security -MaxEvents 1
$base = Get-Item -LiteralPath $PrivateOutput
if (-not $base.PSIsContainer -or ($base.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Use an existing private, non-linked local output directory.'
}
if ($base.FullName.StartsWith('\\')) { throw 'Network paths are not allowed.' }
$run = [Guid]::NewGuid().ToString('N')
$folder = New-Item -ItemType Directory -Path (Join-Path $base.FullName "egis-lab-$run")
$utf8 = [Text.UTF8Encoding]::new($false)
function Write-NewReceipt([string]$Name, $Record) {
    $stream = [IO.File]::Open((Join-Path $folder.FullName $Name), [IO.FileMode]::CreateNew)
    try {
        $writer = [IO.StreamWriter]::new($stream, $utf8)
        $writer.WriteLine(($Record | ConvertTo-Json -Depth 12))
        $writer.Dispose()
    } finally { $stream.Dispose() }
}
$started = [DateTime]::UtcNow
$scenario = 'BENIGN-PROCESS-RECORDED-ORDER-v1'
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$exe = Join-Path $env:SystemRoot 'System32\cmd.exe'
$tokens = @("EGIS-$run-FIRST", "EGIS-$run-SECOND")
Write-NewReceipt 'execution-plan.json' ([ordered]@{
    run_id = $run; scenario_id = $scenario; environment_id = $EnvironmentId
    authorization_id = $AuthorizationId; guest_host = $env:COMPUTERNAME
    authorized_scope = 'OFFLINE_DISPOSABLE_WINDOWS_GUEST_ONLY'
    sensor = 'Microsoft-Windows-Security-Auditing/Security/4688'
    clock = 'guest Windows Security SystemTime recorded UTC; no external clock alignment asserted'
    started_utc = $started.ToString('o'); after_record_id = $last.RecordId
    expected = $tokens; include = 'only exact token, PID, account SID, executable and post-watermark records'
    exclusions = 'all other Security records; no exported raw events from unrelated activity'
    custody = 'PRIVATE_LAB_ONLY_PENDING_PRIVACY_AND_ROLE_REVIEW'
})
$executed = @()
foreach ($token in $tokens) {
    $proc = Start-Process -FilePath $exe -ArgumentList @('/d','/c','echo',$token) -WindowStyle Hidden -PassThru -Wait
    if ($proc.ExitCode -ne 0) { throw 'Benign process did not complete successfully.' }
    $executed += [pscustomobject]@{token=$token; pid=$proc.Id; exit_code=$proc.ExitCode}
}
$found = @{}
$deadline = [DateTime]::UtcNow.AddSeconds(20)
do {
    try {
        $candidates = @(Get-WinEvent -FilterHashtable @{
            LogName='Security'; ProviderName='Microsoft-Windows-Security-Auditing'
            Id=4688; StartTime=$started.ToLocalTime()
        } -MaxEvents 128)
    } catch {
        if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') { throw }
        $candidates = @()
    }
    $found.Clear()
    foreach ($entry in $candidates) {
        $machine = ($entry.MachineName -split '\.')[0]
        if ($entry.RecordId -le $last.RecordId -or $machine -ne $env:COMPUTERNAME) { continue }
        $raw = $entry.ToXml()
        [xml]$xml = $raw
        $fields = @{}
        foreach ($datum in $xml.Event.EventData.Data) { $fields[[string]$datum.Name] = [string]$datum.InnerText }
        $keyFields = @('NewProcessId','SubjectUserSid','NewProcessName','CommandLine')
        if (@($keyFields | Where-Object { -not $fields.ContainsKey($_) }).Count -gt 0) { continue }
        if ($fields.NewProcessId -notmatch '^0x[0-9a-fA-F]+$') { continue }
        $created = [Convert]::ToInt64($fields.NewProcessId.Substring(2),16)
        foreach ($expected in $executed) {
            if ($created -eq $expected.pid -and $fields.SubjectUserSid -eq $sid -and
                $fields.NewProcessName -eq $exe -and $fields.CommandLine -match ('\becho\s+' + [regex]::Escape($expected.token) + '\s*$')) {
                if ($found.ContainsKey($expected.token)) { throw 'Ambiguous process observation.' }
                $found[$expected.token] = @{record_id=$entry.RecordId; utc=[string]$xml.Event.System.TimeCreated.SystemTime; xml=$raw}
            }
        }
    }
    if ($found.Count -lt $tokens.Count) { Start-Sleep -Milliseconds 500 }
} while ($found.Count -lt $tokens.Count -and [DateTime]::UtcNow -lt $deadline)
$records = @()
for ($i=0; $i -lt $tokens.Count; $i++) {
    if (-not $found.ContainsKey($tokens[$i])) { continue }
    $obs = $found[$tokens[$i]]
    $name = "event-$i.xml"
    $path = Join-Path $folder.FullName $name
    $bytes = $utf8.GetBytes($obs.xml)
    $stream = [IO.File]::Open($path, [IO.FileMode]::CreateNew)
    try { $stream.Write($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
    $records += [pscustomobject]@{member=$name; sha256=(Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant()
        event_record_id=$obs.record_id; timestamp_original=$obs.utc; process=$executed[$i]}
}
$complete = $records.Count -eq $tokens.Count
Write-NewReceipt 'manifest.json' ([ordered]@{
    run_id=$run; scenario_id=$scenario; environment_id=$EnvironmentId; authorization_id=$AuthorizationId
    ended_utc=[DateTime]::UtcNow.ToString('o'); observed=$records; matched_all_expected=$complete
    execution_plan_sha256=(Get-FileHash -LiteralPath (Join-Path $folder.FullName 'execution-plan.json')).Hash.ToLowerInvariant()
    independence='NOT_ESTABLISHED; repeated guest or scenario lineage is shared'
    privacy='PENDING_EXACT_EXPORT_REVIEW'; role='UNASSIGNED'; annotation_status='NOT_GOLD'
})
if (-not $complete) { throw 'Expected telemetry did not fully match; do not admit this partial receipt.' }
$folder.FullName
