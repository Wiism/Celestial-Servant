@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist "..\MarketScanner\.venv\Scripts\python.exe" set "PY=..\MarketScanner\.venv\Scripts\python.exe"
if exist "..\MapleAssistant\.venv\Scripts\python.exe" set "PY=..\MapleAssistant\.venv\Scripts\python.exe"
if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
if exist "..\GuildReader\.venv\Scripts\python.exe" set "PY=..\GuildReader\.venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -B app\guild.py
if errorlevel 1 pause
