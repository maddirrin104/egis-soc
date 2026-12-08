#requires -Version 5.1
# Synthetic plumbing test. Never start the recipe or change guest/host policy.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$package = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\scripts\prospective-lab-v2')).Path
$temp = (Resolve-Path -LiteralPath ([IO.Path]::GetTempPath())).Path.TrimEnd('\')
$root = Join-Path $temp ("egis-lab-v2-fixture-" + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $root
try {
    $scope = Join-Path $root 'owner.json'
    @{
        environment_id='LAB-TEST'; authorization_id='SYNTHETIC-AUTHORITY'; guest_host='FAKE-GUEST'
        guest_uuid='11111111-1111-4111-8111-111111111111'; development_host=$env:COMPUTERNAME
        authorized_offline_disposable_guest=$false
    } | ConvertTo-Json | Set-Content -LiteralPath $scope -Encoding UTF8
    foreach ($name in @('Preflight.ps1','Collect.ps1')) {
        $refused = $false
        try { & (Join-Path $package $name) -ScopeFile $scope -PrivateOutput $root -Scenario process }
        catch {
            if ($_.Exception.Message -ne 'Approved isolated guest identity required.') { throw }
            $refused = $true
        }
        if (-not $refused -or @(Get-ChildItem -LiteralPath $root -Directory).Count) {
            throw 'Unauthorized guest did not fail before collection.'
        }
    }
    $fixture = Join-Path $root 'fixtures'
    $null = New-Item -ItemType Directory -Path $fixture
    foreach ($file in @('Collect.ps1','scenarios.json')) {
        Copy-Item -LiteralPath (Join-Path $package $file) -Destination $fixture
    }
    @'
param($ScopeFile,$PrivateOutput,$Scenario)
[pscustomobject]@{
    authorization=(Get-Content -LiteralPath $ScopeFile -Raw | ConvertFrom-Json)
    output=$PrivateOutput; host='FAKE-GUEST'; watermark=80
    provider='Microsoft-Windows-Security-Auditing'; channel='Security'
}
'@ | Set-Content -LiteralPath (Join-Path $fixture 'Preflight.ps1') -Encoding ASCII
    $egisFixtureState = @{ Tag=''; Overflow=$false }
    function Start-Process {
        param($FilePath,$ArgumentList,$WindowStyle,[switch]$Wait,[switch]$PassThru)
        $command = $ArgumentList -join ' '
        if ($command -notmatch '(EGIS-[a-f0-9]{32})-(CHILD|UNRELATED)') {
            throw 'Benign command did not bind a run token.'
        }
        $egisFixtureState.Tag = $Matches[1]
        $id = if ($Matches[2] -eq 'CHILD') { 101 } else { 103 }
        [pscustomobject]@{Id=$id;ExitCode=0}
    }
    function Get-WinEvent {
        param($FilterHashtable,$MaxEvents)
        if ($MaxEvents -ne 257 -or 4688 -notin $FilterHashtable.Id -or
            -not $FilterHashtable.StartTime -or -not $FilterHashtable.EndTime) {
            throw 'Collector did not issue a bounded exact-sensor query.'
        }
        if ($egisFixtureState.Overflow) { return 1..257 }
        $actor = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $exe = Join-Path $env:SystemRoot 'System32\cmd.exe'
        $recorded = [DateTime]::UtcNow.ToString('o')
        foreach ($id in 101..104) {
            $record = 80 + $id - 100
            $parent = if ($id -eq 102) { 101 } else { $PID }
            $line = switch ($id) {
                101 { 'cmd /d /s /c ""cmd.exe" /d /c echo ' + $egisFixtureState.Tag + '-CHILD"' }
                102 { 'cmd /d /c echo ' + $egisFixtureState.Tag + '-CHILD' }
                103 { 'cmd /d /c echo ' + $egisFixtureState.Tag + '-UNRELATED' }
                104 { 'cmd /d /c echo unrelated-noise' }
            }
            $raw = @"
<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><Provider Name="Microsoft-Windows-Security-Auditing"/><EventID>4688</EventID><TimeCreated SystemTime="$recorded"/><EventRecordID>$record</EventRecordID><Channel>Security</Channel><Computer>FAKE-GUEST</Computer></System><EventData><Data Name="SubjectUserSid">$actor</Data><Data Name="NewProcessName">$exe</Data><Data Name="ProcessId">$('0x{0:x}' -f $parent)</Data><Data Name="NewProcessId">$('0x{0:x}' -f $id)</Data><Data Name="CommandLine">$line</Data></EventData></Event>
"@
            $row = [pscustomobject]@{RecordId=$record;MachineName='FAKE-GUEST';Id=4688;Raw=$raw}
            $row | Add-Member ScriptMethod ToXml { $this.Raw } -PassThru
        }
    }
    $captured = & (Join-Path $fixture 'Collect.ps1') -ScopeFile $scope -PrivateOutput $root -Scenario process
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $captured 'receipt.json') | ConvertFrom-Json
    if ($manifest.status -ne 'COMPLETE_PENDING_INTAKE' -or $manifest.records.Count -ne 3 -or
        @(Get-ChildItem -LiteralPath $captured -Filter '*.xml').Count -ne 3) {
        throw 'Synthetic selected membership was not exactly the three expected records.'
    }
    $egisFixtureState.Overflow = $true
    try {
        & (Join-Path $fixture 'Collect.ps1') -ScopeFile $scope -PrivateOutput $root -Scenario process
        throw 'Overflow fixture should have been rejected.'
    } catch {
        if ($_.Exception.Message -notlike 'Query exceeded scope budget*') { throw }
    }
    $failed = @(Get-ChildItem -LiteralPath $root -Directory -Filter 'egis-lab-v2-*' | Where-Object FullName -ne $captured)
    if ($failed.Count -ne 1 -or @(Get-ChildItem -LiteralPath $failed[0].FullName -Filter '*.xml').Count -or
        (Get-Content -Raw -LiteralPath (Join-Path $failed[0].FullName 'receipt.json') | ConvertFrom-Json).status -ne 'FAILED_NOT_ELIGIBLE') {
        throw 'Overflow artifacts were incorrectly exported.'
    }
    'PowerShell collector: unauthorized host refusal, exact synthetic membership and truncated-query refusal PASS'
} finally {
    $resolved = (Resolve-Path -LiteralPath $root).Path
    if ((Split-Path -Parent $resolved).TrimEnd('\') -eq $temp -and
        (Split-Path -Leaf $resolved) -match '^egis-lab-v2-fixture-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
