$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example" -ForegroundColor Yellow
}

Write-Host "Running Ollama Link Handshake..." -ForegroundColor Cyan
python tools/ollama_handshake.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "Ollama handshake failed. Ensure Ollama is running and codellama:latest is pulled." -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host "Starting Selenium -> Playwright Converter Web UI..." -ForegroundColor Green
python tools/server.py
