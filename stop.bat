@echo off
cd /d "%~dp0"
echo Stopping EUDR Compliance Checker...
docker compose down
echo Stopped. Your analyses are kept for next time.
timeout /t 3 >nul
