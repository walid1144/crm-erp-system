@echo off
echo ==========================================
echo    Publishing to NEW GitHub Repository
echo ==========================================
echo.
echo This script will help you create a BRAND NEW repository for your current code.
echo.

:: 1. Authentication Check
echo Checking GitHub authentication...
gh auth status
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Please login to GitHub first:
    gh auth login
    if %ERRORLEVEL% NEQ 0 exit /b
)

:: 2. Rename old origin (Backup)
echo.
echo Backing up existing link...
git remote get-url origin >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    git remote rename origin old-origin-%RANDOM%
) else (
    echo Note: No existing 'origin' found. Proceeding...
)

:: 3. Create New Repo
echo.
echo NOTE: Repo names cannot contain slashes (/). Use dashes (-) instead.
echo Example: crm-v2
echo.
set /p repo_name="Enter NEW Repository Name: "

:: Replace forward slash with dash just in case
set "repo_name=%repo_name:/=-%"

if "%repo_name%"=="" (
    echo No name provided. Exiting.
    exit /b
)

echo.
echo Creating private repository '%repo_name%'...
gh repo create "%repo_name%" --private --source=. --remote=origin --push

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ==========================================
    echo    SUCCESS! Repo created and pushed.
    echo    URL: https://github.com/%USERNAME%/%repo_name%
    echo ==========================================
) else (
    echo.
    echo Failed to create repository. Check messages above.
    echo Note: If 'origin' was renamed, you can restore it manually if needed.
    echo       (Run 'git remote -v' to see current remotes)
)
pause
