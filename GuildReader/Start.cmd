@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto deps
where py >nul 2>&1
if errorlevel 1 goto usepython
py -3 -m venv .venv
if errorlevel 1 goto failed
goto deps
:usepython
python -m venv .venv
if errorlevel 1 goto failed
:deps
if not exist ".venv\installed.txt" goto install
fc /b requirements.txt ".venv\installed.txt" >nul 2>&1
if not errorlevel 1 goto run
:install
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt ".venv\installed.txt" >nul
:run
"%PY%" -B app\guild.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check the error above. Use Python 3.11 or newer.
pause
exit /b 1
