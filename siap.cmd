@echo off
python -c "import sys;assert sys.version_info >= (3,10)" >nul 2>&1
if errorlevel 1 (
  echo Pasang Python 3.10 atau lebih baru dan aktifkan Add Python to PATH.
  exit /b 1
)
python -c "import selenium, PIL; from PIL import Image; print(Image.Resampling.LANCZOS)" >nul 2>&1
if errorlevel 1 (
  python -m pip install -r requirements.txt
  if errorlevel 1 exit /b 1
)
exit /b 0
