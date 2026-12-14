@echo off
rem Build dist\eps2pdf.exe with PyInstaller.
rem Usage: double-click, or run "build_windows.bat" from cmd in the repo folder.
rem Creates a private virtual env (.venv-build) so your global Python stays clean.
setlocal
cd /d "%~dp0"

rem --- 1. Find Python (prefer the py launcher) ----------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo [ERROR] Python 3.9+ not found. Install it from https://www.python.org/
    echo         and tick "Add python.exe to PATH" during setup.
    goto :fail
)

rem --- 2. Build virtual env and install PyInstaller -----------------------
if not exist ".venv-build\Scripts\python.exe" (
    echo [1/3] Creating virtual env .venv-build ...
    %PY% -m venv .venv-build || goto :fail
)
set "VPY=.venv-build\Scripts\python.exe"
echo [2/3] Installing eps2pdf and PyInstaller ...
"%VPY%" -m pip install --upgrade pip >nul || goto :fail
"%VPY%" -m pip install -e ".[build]" || goto :fail

rem --- 3. Build ------------------------------------------------------------
echo [3/3] Building dist\eps2pdf.exe ...
"%VPY%" build_exe.py || goto :fail

if not exist "dist\eps2pdf.exe" (
    echo [ERROR] Build finished but dist\eps2pdf.exe was not created.
    goto :fail
)
"dist\eps2pdf.exe" --version || goto :fail

echo.
echo [OK] Built: %CD%\dist\eps2pdf.exe

rem --- Ghostscript check (needed at run time, not for building) -----------
set "GSFOUND="
where gswin64c >nul 2>nul && set "GSFOUND=1"
if not defined GSFOUND if exist "%ProgramFiles%\gs" set "GSFOUND=1"
if not defined GSFOUND if exist "%ProgramFiles(x86)%\gs" set "GSFOUND=1"
if not defined GSFOUND (
    echo.
    echo [WARN] Ghostscript was not found on this PC. eps2pdf.exe needs it to convert.
    echo        Install it from https://ghostscript.com/releases/gsdnld.html
)
call :maybe_pause
endlocal
exit /b 0

:fail
echo.
echo [FAILED] Build did not complete. See the messages above.
call :maybe_pause
endlocal
exit /b 1

:maybe_pause
rem Keep the window open only when the script was double-clicked.
echo %CMDCMDLINE% | find /i "/c" >nul && pause
exit /b 0
