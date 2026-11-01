@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"

echo ============================================================
echo   Quant Research Workbench - Update Public Tushare Snapshot
echo ============================================================
echo.

python p1\scripts\update_public_data.py
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if "%EXIT_CODE%"=="0" (
    echo Update process completed successfully.
) else (
    echo Update process did not finish. Review the message above before retrying.
)
echo.
pause
exit /b %EXIT_CODE%
