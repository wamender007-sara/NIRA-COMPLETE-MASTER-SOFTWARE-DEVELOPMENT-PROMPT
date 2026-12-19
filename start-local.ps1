# NIRA Local Edition Launcher (Windows PowerShell)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting NIRA Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -NoNewWindow -FilePath "$Root\backend\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "$Root\backend"

Write-Host "Starting NIRA Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Set-Location "$Root\frontend"
npm run dev
