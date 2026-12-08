#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $ScopeFile,
    [Parameter(Mandatory)][string] $PrivateOutput,
    [Parameter(Mandatory)][ValidateSet('process','auth','objects')][string] $Scenario
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$catalogPath = Join-Path $PSScriptRoot 'scenarios.json'
$catalog = Get-Content -Raw -LiteralPath $catalogPath | ConvertFrom-Json
$spec = $catalog.scenarios.$Scenario
$ready = & (Join-Path $PSScriptRoot 'Preflight.ps1') @PSBoundParameters
if ($Scenario -eq 'auth') {
    # Authenticate only to this guest and never put a password on a command line.
    $password = Read-Host 'Password for the authorized guest test account' -AsSecureString
    if (-not ('EgisLocalLogon' -as [type])) {
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class EgisLocalLogon {
  [DllImport("advapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
  [return: MarshalAs(UnmanagedType.Bool)]
  private static extern bool LogonUser(string name, string domain, IntPtr password, int type, int provider, out IntPtr token);
  [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr token);
  public static int TryLocal(string name, IntPtr password) {
    IntPtr token;
    if (!LogonUser(name, ".", password, 2, 0, out token)) return Marshal.GetLastWin32Error();
    CloseHandle(token);
    return 0;
  }
}
"@
    }
    # Refresh the watermark after the interactive prompt.
    $ready = & (Join-Path $PSScriptRoot 'Preflight.ps1') @PSBoundParameters
}
$scope = $ready.authorization
$run = [Guid]::NewGuid().ToString('N')
$tag = "EGIS-$run"
$root = New-Item -ItemType Directory -Path (Join-Path $ready.output "egis-lab-v2-$run")
$utf8 = [Text.UTF8Encoding]::new($false)
function Save-Bytes([string]$name, [string]$body) {
    $p = Join-Path $root.FullName $name
    $stream = [IO.File]::Open($p, [IO.FileMode]::CreateNew)
    try { $bytes = $utf8.GetBytes($body); $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
    (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Save-Json([string]$name, $value) { Save-Bytes $name ($value | ConvertTo-Json -Depth 10) }
function Pid-Equals($value, [long]$expected) {
    $value -match '^0x[0-9a-fA-F]{1,12}$' -and [Convert]::ToInt64($value.Substring(2),16) -eq $expected
}
$actor = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$exe = Join-Path $env:SystemRoot 'System32\cmd.exe'
$file = Join-Path $root.FullName 'probe.txt'
$registry = "HKCU:\Software\$tag"
$targetSid = if ($Scenario -eq 'auth') { (Get-LocalUser -Name $scope.test_account).SID.Value } else { $null }
$operations = switch ($Scenario) {
    process { @("cmd /d /c $exe /d /c echo $tag-CHILD", "cmd /d /c echo $tag-UNRELATED") }
    auth { @('Local LogonUser type 2 with correct secret, close handle', 'Local LogonUser type 2 with one deliberately invalid secret') }
    objects { @("Create $file", "Append to $file", "Delete own $file", "Create $registry and set Probe to $tag", "Remove own Probe and empty key") }
}
$started = [DateTime]::UtcNow
$planHash = Save-Json 'plan.json' ([ordered]@{
    version=$catalog.version; run_id=$run; scenario=$Scenario; template=$spec.template
    scenario_manifest_sha256=(Get-FileHash -LiteralPath $catalogPath).Hash.ToLowerInvariant()
    environment_id=$scope.environment_id; authorization_id=$scope.authorization_id; guest_uuid=$scope.guest_uuid
    host_original=$ready.host; provider=$ready.provider; channel=$ready.channel; clock=$catalog.clock
    started_utc=$started.ToString('o'); after_record_id=$ready.watermark
    expected_observations=$spec.observations; operations=$operations; actor_sid=$actor; driver_pid=$PID
    test_account=if ($Scenario -eq 'auth') { $scope.test_account } else { $null }
    test_sid=$targetSid; cmd=$exe; file=$file; registry_target="HKU\$actor\Software\$tag\Probe"
    inclusion='Exact local sensor, post-watermark ID, bounded time and operation-specific fields'
    exclusion='Everything else, including untagged records; no whole log export'
    custody='PRIVATE_CONTROLLED_LAB'; privacy='PENDING_REVIEW'; role='UNASSIGNED'; gold='NOT_GOLD'
})
$actual = [ordered]@{}
$records = @()
$complete = $false
try {
    switch ($Scenario) {
        process {
            $parentArgs = '/d /s /c ""' + $exe + '" /d /c echo ' + $tag + '-CHILD"'
            $parent = Start-Process -FilePath $exe -ArgumentList $parentArgs -WindowStyle Hidden -Wait -PassThru
            $other = Start-Process -FilePath $exe -ArgumentList @('/d','/c','echo',"$tag-UNRELATED") -WindowStyle Hidden -Wait -PassThru
            $actual.parent_pid = $parent.Id; $actual.unrelated_pid = $other.Id
            $actual.parent_exit = $parent.ExitCode; $actual.unrelated_exit = $other.ExitCode
            if ($parent.ExitCode -ne 0 -or $other.ExitCode -ne 0) { throw 'Process recipe failed.' }
        }
        auth {
            $secret = [Runtime.InteropServices.Marshal]::SecureStringToGlobalAllocUnicode($password)
            try {
                $actual.success = [EgisLocalLogon]::TryLocal($scope.test_account, $secret) -eq 0
                if (-not $actual.success) { throw 'Correct test credential did not authenticate; no second attempt.' }
            } finally {
                [Runtime.InteropServices.Marshal]::ZeroFreeGlobalAllocUnicode($secret)
                $password.Dispose()
            }
            $wrong = [Runtime.InteropServices.Marshal]::StringToHGlobalUni([Guid]::NewGuid().ToString('N'))
            try {
                $actual.win32_error = [EgisLocalLogon]::TryLocal($scope.test_account, $wrong)
                $actual.failure = $actual.win32_error -eq 1326
            } finally {
                [Runtime.InteropServices.Marshal]::ZeroFreeGlobalAllocUnicode($wrong)
            }
            if (-not $actual.failure -or $actual.win32_error -ne 1326) { throw 'Expected invalid password outcome missing.' }
        }
        objects {
            $actual.created_sha256 = Save-Bytes 'probe.txt' $tag
            [IO.File]::AppendAllText($file, '-APPENDED', $utf8)
            $actual.modified_sha256 = (Get-FileHash -LiteralPath $file).Hash.ToLowerInvariant()
            [IO.File]::Delete($file)
            $actual.deleted = -not [IO.File]::Exists($file)
            if (Test-Path -LiteralPath $registry) { throw 'Unique registry scope already exists.' }
            New-Item -Path $registry | Out-Null
            try {
                New-ItemProperty -LiteralPath $registry -Name Probe -PropertyType String -Value $tag | Out-Null
                $actual.registry_roundtrip = (Get-ItemPropertyValue -LiteralPath $registry -Name Probe) -ceq $tag
                Remove-ItemProperty -LiteralPath $registry -Name Probe
            } finally {
                $ownKey = Get-Item -LiteralPath $registry
                if ($ownKey.SubKeyCount -eq 0 -and $ownKey.ValueCount -eq 0) {
                    # No recursive or forced removal of an existing key.
                    [Microsoft.Win32.Registry]::CurrentUser.DeleteSubKey("Software\$tag", $false)
                }
                $ownKey.Close()
            }
            if (-not $actual.deleted -or -not $actual.registry_roundtrip) { throw 'Object recipe failed.' }
        }
    }
    $timer = [Diagnostics.Stopwatch]::StartNew()
    do {
        $found = @{}
        try {
            $entries = @(Get-WinEvent -FilterHashtable @{
                LogName=$ready.channel; ProviderName=$ready.provider; Id=[int[]]$spec.ids
                StartTime=$started.ToLocalTime(); EndTime=[DateTime]::Now
            } -MaxEvents 257)
        } catch {
            if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') { throw }
            $entries = @()
        }
        if ($entries.Count -ge 257) { throw 'Query exceeded scope budget; no truncated result accepted.' }
        foreach ($entry in $entries) {
            if ($entry.RecordId -le $ready.watermark -or $entry.MachineName -ine $ready.host) { continue }
            $raw = $entry.ToXml()
            [xml]$xml = $raw
            $f = @{}
            foreach ($node in $xml.Event.EventData.Data) { $f[[string]$node.Name] = [string]$node.InnerText }
            $label = $null
            switch ($Scenario) {
                process {
                    if ($f['SubjectUserSid'] -ne $actor -or $f['NewProcessName'] -ine $exe) { continue }
                    $line = [string]$f['CommandLine']
                    if ($line -match ('\becho\s+' + $tag + '-CHILD"\s*$') -and
                        (Pid-Equals $f['NewProcessId'] $actual.parent_pid) -and (Pid-Equals $f['ProcessId'] $PID)) { $label = 'parent' }
                    elseif ($line -match ("\becho\s+$tag-CHILD\s*$") -and (Pid-Equals $f['ProcessId'] $actual.parent_pid)) { $label = 'child' }
                    elseif ($line -match ("\becho\s+$tag-UNRELATED\s*$") -and
                        (Pid-Equals $f['NewProcessId'] $actual.unrelated_pid) -and (Pid-Equals $f['ProcessId'] $PID)) { $label = 'unrelated' }
                }
                auth {
                    if ($f['SubjectUserSid'] -ne $actor -or -not (Pid-Equals $f['ProcessId'] $PID) -or
                        $f['TargetUserName'] -ine $scope.test_account -or $f['LogonType'] -ne '2' -or
                        $f['IpAddress'] -notin @('-', '', '127.0.0.1', '::1')) { continue }
                    if ($entry.Id -eq 4624 -and $f['TargetUserSid'] -eq $targetSid) { $label = 'success' }
                    if ($entry.Id -eq 4625 -and $f['SubStatus'] -eq '0xc000006a') { $label = 'failure' }
                }
                objects {
                    if ($f['ProcessId'] -ne [string]$PID -or $f['Image'] -ine (Join-Path $PSHOME 'powershell.exe')) { continue }
                    if ($entry.Id -eq 11 -and $f['TargetFilename'] -ieq $file) { $label = 'file_create' }
                    if ($entry.Id -eq 26 -and $f['TargetFilename'] -ieq $file) { $label = 'file_delete' }
                    if ($entry.Id -eq 13 -and $f['TargetObject'] -ieq "HKU\$actor\Software\$tag\Probe" -and
                        $f['EventType'] -eq 'SetValue' -and $f['Details'] -ceq $tag) { $label = 'registry_set' }
                }
            }
            if ($label) {
                if ($found.ContainsKey($label)) { throw 'Ambiguous or duplicate matching records.' }
                $found[$label] = @{raw=$raw; id=[long]$entry.RecordId; utc=[string]$xml.Event.System.TimeCreated.SystemTime}
            }
        }
        if ($found.Count -eq $spec.observations.Count) { break }
        Start-Sleep -Milliseconds 500
    } while ($timer.Elapsed.TotalSeconds -lt 20)
    if ($found.Count -ne $spec.observations.Count) { throw 'Expected exact observations missing; no XML export eligible.' }
    foreach ($label in $spec.observations) {
        $observation = $found[$label]
        $name = "$label.xml"
        $hash = Save-Bytes $name $observation.raw
        $records += @{role=$label; member=$name; sha256=$hash; event_record_id=$observation.id; timestamp_original=$observation.utc}
    }
    $complete = $true
} finally {
    $null = Save-Json 'receipt.json' ([ordered]@{
        version=$catalog.version; run_id=$run; plan_sha256=$planHash; ended_utc=[DateTime]::UtcNow.ToString('o')
        execution=$actual; records=$records; status=if ($complete) { 'COMPLETE_PENDING_INTAKE' } else { 'FAILED_NOT_ELIGIBLE' }
    })
}
$root.FullName
