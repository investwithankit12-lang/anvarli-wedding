@echo off
title Occasios - Website Preview
cd /d "C:\Users\ghosh\OneDrive\Desktop\wedding"
echo ========================================================
echo   Launching Occasios Website Preview
echo   Opening in your browser at: http://localhost:8000
echo ========================================================
echo.
timeout /t 1 /nobreak >nul
start http://localhost:8000
python server.py
pause
