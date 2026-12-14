@echo off
rem Build dist\eps2pdf.exe with PyInstaller.
rem Runs install_packages.bat first if the build env (.venv-build) is missing.
rem Usage: double-click, or run "build_windows.bat" from cmd in the repo folder.
setlocal
cd /d "%~dp0"

set "VPY=.venv-build\Scripts\python.exe"
if not exist "%VPY%" (
    echo Build env not found. Running install_packages.bat first ...
    call install_packages.bat nopause || goto :fail
)
"%VPY%" -c "import PyInstaller, PySide6" 2>nul || (
    echo PyInstaller or PySide6 missing. Running install_packages.bat ...
    call install_packages.bat nopause || goto :fail
)

echo Building dist\eps2pdf.exe and dist\eps2pdf-gui.exe ...
"%VPY%" build_exe.py || goto :fail
if not exist "dist\eps2pdf.exe" (
    echo [ERROR] Build finished but dist\eps2pdf.exe was not created.
    goto :fail
)
if not exist "dist\eps2pdf-gui.exe" (
    echo [ERROR] Build finished but dist\eps2pdf-gui.exe was not created.
    goto :fail
)
"dist\eps2pdf.exe" --version || goto :fail

echo.
echo [OK] Built:
echo      %CD%\dist\eps2pdf.exe
echo      %CD%\dist\eps2pdf-gui.exe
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
