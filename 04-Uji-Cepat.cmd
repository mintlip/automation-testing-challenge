@echo off
setlocal
cd /d "%~dp0"
call siap.cmd
if errorlevel 1 goto error
echo Pastikan browser dari percobaan sebelumnya sudah ditutup.
echo Tahap 1. Dua percobaan OCR memakai data dan hasil OCR baru.
python -u ocr_challenge.py --rounds 2 --auto-close
if errorlevel 1 echo OCR belum selesai. Periksa hasilnya setelah uji form.
echo Tahap 2. Mengisi 50 baris Excel. Checklist latihan diproses otomatis.
python -u form_challenge.py --fast
if not errorlevel 1 exit /b 0
:error
echo Proses berhenti. Periksa pesan di atas.
pause
exit /b 1
