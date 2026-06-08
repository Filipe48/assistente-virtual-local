param(
    [ValidateSet("hub", "hub-web", "hub-native", "api", "pwa", "web", "python")]
    [string]$Task = "hub",
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$TaskArgs = @()
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Ambiente .venv nao encontrado."
    Write-Host "Crie com:"
    Write-Host ".\bootstrap_venv.cmd"
    exit 1
}

try {
    & $VenvPython -c "import sys, requests, fastapi, PySide6, ddgs, llama_cpp, uvicorn, httpx, pypdf, multipart; sys.exit(0)" *> $null
    if ($LASTEXITCODE -ne 0) {
        throw "Imports obrigatorios falharam."
    }
} catch {
    Write-Host ".venv encontrado, mas ainda nao esta completo."
    Write-Host "Rode:"
    Write-Host ".\bootstrap_venv.cmd"
    exit 1
}

$env:PYTHONPATH = "$ProjectRoot\src;$ProjectRoot;" + $env:PYTHONPATH

switch ($Task) {
    "hub" {
        & $VenvPython -m apps.hub_web.window @TaskArgs
    }
    "hub-native" {
        & $VenvPython -m apps.hub.window @TaskArgs
    }
    "hub-web" {
        & $VenvPython -m apps.hub_web.window @TaskArgs
    }
    "api" {
        & $VenvPython -m assistant_api.server @TaskArgs
    }
    "pwa" {
        Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile", "-Command", "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8765/'" | Out-Null
        & $VenvPython -m assistant_api.server @TaskArgs
    }
    "web" {
        Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile", "-Command", "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8765/'" | Out-Null
        & $VenvPython -m assistant_api.server @TaskArgs
    }
    "python" {
        & $VenvPython @TaskArgs
    }
}

if ($LASTEXITCODE -ne $null -and $LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
