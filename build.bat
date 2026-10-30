@echo off
REM ============================================================
REM  Builds tSampler.exe from sampler.py
REM  Requirements: Python 3.10 or newer, installed and added to PATH.
REM  Usage: double-click this file. Result: dist\tSampler.exe
REM ============================================================

echo Installing required packages...
python -m pip install --upgrade -r requirements.txt pyinstaller
if errorlevel 1 goto :error

echo.
echo Building tSampler.exe ...
python -m PyInstaller --onefile --windowed --name tSampler sampler.py
if errorlevel 1 goto :error

echo.
echo ============================================================
echo  Done! Your program is here:  dist\tSampler.exe
echo  Copy tSampler.exe anywhere you like. Your projects are kept in
echo  Documents\tSampler Projects (see Settings > About).
echo ============================================================
pause
exit /b 0

:error
echo.
echo Something went wrong. Check that Python is installed and on PATH.
pause
exit /b 1
