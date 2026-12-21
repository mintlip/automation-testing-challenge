@echo off
setlocal
cd /d "%~dp0"
call siap.cmd
if errorlevel 1 goto error
python -u ocr_challenge.py --rounds 2
if not errorlevel 1 exit /b 0
:error
echo Proses berhenti. Periksa pesan di atas.
pause
exit /b 1
