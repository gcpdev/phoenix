@echo off
echo Restarting Phoenix Backend...

REM Find the process using port 5000 and kill it
for /f "tokens=5" %%a in ('netstat -aon ^| find ":5000" ^| find "LISTENING"') do (
  taskkill /F /PID %%a
)

REM Wait a moment for the port to be released
timeout /t 2

REM Start the server again in a new window
start "Phoenix Backend" python api.py
