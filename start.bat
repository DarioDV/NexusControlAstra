@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe goto error
if not exist secrets (
    .venv\Scripts\python.exe -B setup_https.py
    if errorlevel 1 goto error
    echo Segui docs\HTTPS.md per provare Safari o installare il profilo.
)
for %%F in (server.pem server.key) do if not exist secrets\%%F (
    echo Certificati incompleti. Vedi docs\HTTPS.md.
    goto error
)
.venv\Scripts\python.exe -B main.py
if not errorlevel 1 exit /b 0
:error
echo Verifica config.json e le dipendenze con install.bat.
pause
exit /b 1
