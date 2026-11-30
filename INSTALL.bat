@echo off
cd /d "%~dp0"
echo === KHANBABA AI Trading Desk: install ===
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install 64-bit Python from python.org and tick Add python.exe to PATH, then run this again.
  pause
  exit /b 1
)
python -c "import struct,sys; sys.exit(0 if struct.calcsize('P')*8==64 else 1)"
if errorlevel 1 (
  echo This needs 64-bit Python. Install the 64-bit version from python.org.
  pause
  exit /b 1
)
if not exist venv python -m venv venv
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Install failed. Check your internet connection and read docs\TROUBLESHOOTING.md
  pause
  exit /b 1
)
echo.
echo Running self-tests...
python -m pytest -q
echo.
echo Install finished. Next: open MetaTrader 5, log in to a DEMO account, then double-click START_TRADING_DESK.bat
pause
