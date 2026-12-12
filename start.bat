@echo off
title EUDR Compliance Checker
cd /d "%~dp0"

echo.
echo  EUDR Compliance Checker
echo  -----------------------
echo.

docker info >nul 2>&1
if errorlevel 1 (
    echo  Docker Desktop is not running.
    echo  Open Docker Desktop, wait for "Engine running" and run this file again.
    echo.
    pause
    exit /b 1
)

echo  Starting database, API and web app. The first run takes a few minutes...
docker compose up -d --build
if errorlevel 1 (
    echo.
    echo  Something went wrong. Scroll up to see the error.
    pause
    exit /b 1
)

echo.
echo  Waiting for the web app to answer...
set /a tries=0
:wait
set /a tries+=1
curl -s -o nul http://localhost:3000
if not errorlevel 1 goto ready
if %tries% geq 60 (
    echo  The web app did not answer after 2 minutes. Check: docker compose logs web
    pause
    exit /b 1
)
timeout /t 2 /nobreak >nul
goto wait

:ready
echo.
echo  Ready!
echo    Web app:  http://localhost:3000
echo    API docs: http://localhost:8000/docs
echo.
echo  To stop everything, run stop.bat
start "" http://localhost:3000
timeout /t 5 >nul
