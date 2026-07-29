param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"

if ($Install) {
    python -m venv .venv
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}

if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    Write-Error "Entorno no encontrado. Ejecute primero: .\run.ps1 -Install"
}

& .\.venv\Scripts\python.exe app.py --gui

