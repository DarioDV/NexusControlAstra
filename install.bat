@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 set "PY=py -3"
%PY% -c "import sys;print(sys.version);sys.exit(sys.version_info < (3,10))" || goto missing
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
.venv\Scripts\python.exe -c "import sys;sys.exit(sys.version_info < (3,10))" || goto missing
.venv\Scripts\python.exe -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt || goto failed
if not exist config.json copy config.example.json config.json >nul
echo Installazione completata. Esegui start.bat
exit /b 0
:missing
echo Serve Python 3.10 o successivo nel PATH e nella .venv.
goto error
:failed
echo Installazione fallita. Controlla rete, pip e permessi.
:error
pause
exit /b 1
