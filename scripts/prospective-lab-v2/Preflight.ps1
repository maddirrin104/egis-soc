#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $ScopeFile,
    [Parameter(Mandatory)][string] $PrivateOutput,
    [Parameter(Mandatory)][ValidateSet('process','auth','objects')][string] $Scenario
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$scope = Get-Content -Raw -LiteralPath $ScopeFile | ConvertFrom-Json
foreach ($key in @('environment_id','authorization_id','guest_host','guest_uuid','development_host')) {
    if ($scope.$key -notmatch '^[A-Za-z0-9][A-Za-z0-9_.-]{1,79}$') { throw 'Invalid authorization scope.' }
}
$system = Get-CimInstance Win32_ComputerSystem
$product = Get-CimInstance Win32_ComputerSystemProduct
if ($scope.authorized_offline_disposable_guest -isnot [bool] -or
    -not $scope.authorized_offline_disposable_guest -or
    $scope.guest_uuid -notmatch '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$' -or
    $scope.guest_uuid -match '^(00000000|ffffffff)-' -or
    $scope.guest_uuid -ne $product.UUID -or $scope.guest_host -ne $env:COMPUTERNAME -or
    $scope.development_host -eq $env:COMPUTERNAME -or $system.PartOfDomain -or
    ("$($system.Manufacturer) $($system.Model)" -notmatch 'Virtual Machine|VirtualBox|VMware|QEMU|KVM|Parallels')) {
    throw 'Approved isolated guest identity required.'
}
if (@(Get-NetAdapter -IncludeHidden | Where-Object Status -eq 'Up').Count -or
    @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object {
        $_.OperationalStatus -eq 'Up' -and $_.NetworkInterfaceType -ne 'Loopback'
    }).Count) { throw 'All non-loopback guest networking must be disconnected.' }
$base = Get-Item -LiteralPath $PrivateOutput
if (-not $base.PSIsContainer -or $base.FullName -notmatch '^[A-Za-z]:\\' -or
    [IO.DriveInfo]::new($base.PSDrive.Root).DriveType -ne 'Fixed') {
    throw 'Use an existing private local fixed-volume directory.'
}
for ($part = $base; $null -ne $part; $part = $part.Parent) {
    if ($part.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked output forbidden.' }
}
$channel = 'Security'
$provider = 'Microsoft-Windows-Security-Auditing'
if ($Scenario -eq 'objects') {
    $channel = 'Microsoft-Windows-Sysmon/Operational'
    $provider = 'Microsoft-Windows-Sysmon'
}
$log = Get-WinEvent -ListLog $channel
if (-not $log.IsEnabled -or $log.RecordCount -lt 1) { throw 'Enable and verify existing guest instrumentation before retrying.' }
$policy = @()
if ($Scenario -ne 'objects') {
    # English auditpol reporting is required; unknown/localized policy fails closed.
    $subcategory = if ($Scenario -eq 'process') { '{0CCE922B-69AE-11D9-BED3-505054503030}' } else { '{0CCE9215-69AE-11D9-BED3-505054503030}' }
    $policy = @(& "$env:SystemRoot\System32\auditpol.exe" /get "/subcategory:$subcategory" /r | ConvertFrom-Csv)
    if ($LASTEXITCODE -ne 0 -or $policy.Count -ne 1 -or
        -not $policy[0].PSObject.Properties['Inclusion Setting'] -or
        $policy[0].'Inclusion Setting' -notmatch 'Success' -or
        ($Scenario -eq 'auth' -and $policy[0].'Inclusion Setting' -notmatch 'Failure')) {
        throw 'Required Success/Failure auditing not verified.'
    }
}
if ($Scenario -eq 'process') {
    $setting = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Audit' -Name ProcessCreationIncludeCmdLine_Enabled
    if ($setting -ne 1) { throw 'Existing process command-line instrumentation required.' }
}
if ($Scenario -eq 'auth') {
    if ($scope.test_account -notmatch '^egislab[a-z0-9_-]{1,12}$' -or
        $scope.one_failed_logon_authorized -isnot [bool] -or -not $scope.one_failed_logon_authorized) {
        throw 'Dedicated local account and authorization for one failed attempt required.'
    }
    $test = Get-LocalUser -Name $scope.test_account
    $current = [Security.Principal.WindowsIdentity]::GetCurrent().User
    if (-not $test.Enabled -or $test.SID -eq $current) { throw 'Use a separate enabled test account.' }
}
# For Sysmon the channel is verified here. Exact filter coverage is verified by
# the post-watermark records; no filter or audit policy is installed by this script.
$last = Get-WinEvent -LogName $channel -MaxEvents 1
[pscustomobject]@{
    authorization = $scope; output = $base.FullName; channel = $channel
    provider = $provider; host = $last.MachineName; watermark = [long]$last.RecordId
    instrumentation = if ($Scenario -eq 'objects') { 'CHANNEL_ONLY_EXACT_FILTER_COVERAGE_NOT_YET_VERIFIED' } else { 'AUDIT_POLICY_VERIFIED_EXACT_OBSERVATION_PENDING' }
}
