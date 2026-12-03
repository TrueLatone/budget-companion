@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
  if errorlevel 1 (
    python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
    if errorlevel 1 (
      echo Python 3.12 is required. Register it with py or put Python 3.12 on PATH.
      exit /b 1
    )
    python -m venv .venv
  ) else (
    py -3.12 -m venv .venv
  )
  if errorlevel 1 exit /b 1
)
set "BP_PY=.venv\Scripts\python.exe"
"%BP_PY%" -m pip install -r requirements-verified.txt || exit /b 1
if not exist ".env" (
  "%BP_PY%" -c "import secrets; from pathlib import Path; Path('.env').write_text('FLASK_SECRET_KEY='+secrets.token_hex(32)+'\nDATABASE_URL=sqlite:///budget_companion_dev.db\n', encoding='utf-8')" || exit /b 1
)
set "DATABASE_URL=sqlite:///budget_companion_dev.db"
"%BP_PY%" -m flask --app app db upgrade || exit /b 1
"%BP_PY%" -m flask --app app complete-schedules || exit /b 1
"%BP_PY%" -m flask --app app run
