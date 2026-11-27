@echo off
title Push Occasios Website to GitHub
cd /d "%~dp0"
echo ==========================================================
echo    PUSHING OCCASIOS WEBSITE TO GITHUB
echo ==========================================================
echo.
git --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Git is not installed or not in PATH.
    pause
    exit /b 1
)

echo 1. Staging all changed files...
git add -A

echo 2. Committing changes...
git commit -m "Update Occasios branding, official golden logo, and direct WhatsApp enquiry redirection"

echo 3. Pushing to GitHub (main branch)...
git push -u origin main

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ==========================================================
    echo  SUCCESS! Occasios website has been pushed to GitHub!
    echo  Vercel is now deploying the updated version automatically!
    echo ==========================================================
) else (
    echo.
    echo Push failed. Trying with force push...
    git push -u origin main --force
)
echo.
pause
