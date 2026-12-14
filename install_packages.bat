@echo off
rem Install everything needed to build and run eps2pdf on Windows.
rem   1. Python packages (eps2pdf, PyInstaller, test tools) into .venv-build
rem   2. Ghostscript (needed at run time) via winget, if it is not installed
rem Usage: double-click, or run "install_packages.bat" from cmd in the repo folder.
setlocal
set "NOPAUSE=%~1"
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

rem --- 2. Virtual env + Python packages -----------------------------------
if not exist ".venv-build\Scripts\python.exe" (
    echo [1/2] Creating virtual env .venv-build ...
    %PY% -m venv .venv-build || goto :fail
)
set "VPY=.venv-build\Scripts\python.exe"
echo [1/2] Installing Python packages: eps2pdf, PySide6, PyInstaller, pytest, pypdf ...
"%VPY%" -m pip install --upgrade pip >nul || goto :fail
"%VPY%" -m pip install -e ".[build,gui,test]" || goto :fail

rem --- 3. Ghostscript ------------------------------------------------------
echo [2/2] Checking Ghostscript ...
call :find_gs
if defined GSFOUND (
    echo       Ghostscript is already installed.
    goto :done
)
where winget >nul 2>nul
if errorlevel 1 goto :gs_manual
echo       Installing Ghostscript with winget (you may see an admin prompt) ...
winget install --id ArtifexSoftware.GhostScript --exact --silent --accept-package-agreements --accept-source-agreements
call :find_gs
if defined GSFOUND (
    echo       Ghostscript installed.
    goto :done
)

:gs_manual
echo.
echo [WARN] Could not install Ghostscript automatically.
echo        Download and install it from https://ghostscript.com/releases/gsdnld.html
echo        (Python packages are installed; you can still build the exe.)

:done
echo.
echo [OK] Packages installed. Next: run build_windows.bat
call :maybe_pause
endlocal
exit /b 0

:fail
echo.
echo [FAILED] Package installation did not complete. See the messages above.
call :maybe_pause
endlocal
exit /b 1

:find_gs
set "GSFOUND="
where gswin64c >nul 2>nul && set "GSFOUND=1"
if not defined GSFOUND if exist "%ProgramFiles%\gs\gs*" set "GSFOUND=1"
if not defined GSFOUND if exist "%ProgramFiles(x86)%\gs\gs*" set "GSFOUND=1"
exit /b 0

:maybe_pause
rem Keep the window open only when the script was double-clicked
rem (and not when build_windows.bat calls it with "nopause").
if /i "%NOPAUSE%"=="nopause" exit /b 0
echo %CMDCMDLINE% | find /i "/c" >nul && pause
exit /b 0
