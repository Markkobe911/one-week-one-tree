@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "P=%LOCALAPPDATA%\hermes\hermes-agent\venv\Scripts\python.exe"
if defined HERMES_HOME if exist "%HERMES_HOME%\hermes-agent\venv\Scripts\python.exe" set "P=%HERMES_HOME%\hermes-agent\venv\Scripts\python.exe"
if exist "%P%" goto run
py -3 -c "1" >nul 2>nul && (py -3 start.py & goto end)
python -c "1" >nul 2>nul && (python start.py & goto end)
echo Python not found. Please install Hermes first.
goto end
:run
"%P%" start.py
:end
pause
