param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Venv = Join-Path $Root ".venv-train"

if (-not (Test-Path $Venv)) {
    & $Python -m venv $Venv
}

$TrainPython = Join-Path $Venv "Scripts\python.exe"
& $TrainPython -m pip install --upgrade pip

Write-Host "Ambiente de treino pronto em $Venv"
Write-Host "Treinar roteador auxiliar:"
Write-Host "  & '$TrainPython' scripts\train_auxiliary_router.py"
