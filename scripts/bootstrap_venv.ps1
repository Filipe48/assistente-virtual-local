param()

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvDir = Join-Path $ProjectRoot ".venv"

if (Test-Path $VenvDir) {
    $healthy = $false
    try {
        & (Join-Path $VenvDir "Scripts\python.exe") -c "import sys; sys.exit(0)" *> $null
        if ($LASTEXITCODE -eq 0) { $healthy = $true }
    } catch {
        $healthy = $false
    }
    if (-not $healthy) {
        Remove-Item -LiteralPath $VenvDir -Recurse -Force
    }
}

if (-not (Test-Path $VenvDir)) {
    py -3 -m venv $VenvDir
}

$PythonExe = Join-Path $VenvDir "Scripts\python.exe"
& $PythonExe -m pip install --upgrade pip
& $PythonExe -m pip install --prefer-binary -r (Join-Path $ProjectRoot "requirements.lock")

Write-Host ""
Write-Host "Ambiente pronto em .venv"
Write-Host "Use:"
Write-Host ".\\run.cmd"
