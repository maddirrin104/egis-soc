param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Output,
    [string]$PythonExe = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$environment = @{
    PYTHONPATH = "${repo};${repo}/src;${repo}/scripts"
    PYTHONDONTWRITEBYTECODE = '1'
    HF_HUB_OFFLINE = '1'
    TRANSFORMERS_OFFLINE = '1'
}
$previous = @{}
try {
    foreach ($name in $environment.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process')
    }
    & $PythonExe -B (Join-Path $PSScriptRoot 'fasttrack_offline_replay.py') --source $Source --output $Output
    if ($LASTEXITCODE -ne 0) { throw "Offline replay failed (exit $LASTEXITCODE)." }
}
finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
