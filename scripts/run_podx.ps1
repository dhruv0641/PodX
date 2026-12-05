# ==============================================================================
# PodX - Autonomous Local AI Podcast Studio Launcher for Windows (PowerShell)
# ==============================================================================
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "         PodX — Elite Knowledge AI Podcast Studio                " -ForegroundColor Magenta
Write-Host "=================================================================" -ForegroundColor Cyan

$baseDir = Split-Path -Parent $PSScriptRoot
Set-Location $baseDir
$podxPython = Join-Path $baseDir '.venv\Scripts\python.exe'
if (-not (Test-Path $podxPython)) { throw 'PodX virtual environment is missing. Run python -m venv .venv and .venv\Scripts\python.exe -m pip install -r requirements.txt' }
$podxModel = Join-Path $baseDir 'models\kokoro\kokoro-v1.0.onnx'
$podxVoices = Join-Path $baseDir 'models\kokoro\voices-v1.0.bin'
if (-not (Test-Path $podxModel) -or -not (Test-Path $podxVoices)) {
    throw 'Matching Kokoro v1.0 assets are missing. Run .\scripts\install_kokoro_model.ps1 once while online.'
}

# 1. Hardware Audit
Write-Host "`n[1/4] Auditing system hardware capabilities..." -ForegroundColor Yellow
& $podxPython scripts\detect_hardware.py

# 2. Database Schema and Voices Check
Write-Host "`n[2/4] Initializing SQLite database and verifying 24 voice profiles..." -ForegroundColor Yellow
& $podxPython -c "
import sys
sys.path.insert(0, '.')
from database.db_manager import db_manager
db_manager.seed_default_voices('configs/voice_profiles.json')
voices = db_manager.get_all_voices()
print(f'Database verified: {len(voices)} active voice profiles.')
"

# 3. Build Frontend if needed
if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "`n[3/4] Building production React frontend..." -ForegroundColor Yellow
    npm --prefix frontend run build
} else {
    Write-Host "`n[3/4] Production frontend build verified in frontend\dist." -ForegroundColor Green
}

# 4. Start Server
Write-Host "`n[4/4] Starting PodX Unified Server on http://127.0.0.1:8001 ..." -ForegroundColor Cyan
Write-Host "Access the Studio in your browser: http://127.0.0.1:8001" -ForegroundColor Green
& $podxPython -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
