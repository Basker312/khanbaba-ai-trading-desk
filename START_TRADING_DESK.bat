@echo off
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
  echo Run INSTALL.bat first.
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
echo Starting KHANBABA AI Trading Desk. Keep this window open.
echo MetaTrader 5 must be open and logged in to a DEMO account.
if exist config\telegram.json start "KHANBABA SIGNAL BOT" cmd /k "call venv\Scripts\activate.bat && python run_bot.py"
start "" http://127.0.0.1:8000
python server.py
pause
