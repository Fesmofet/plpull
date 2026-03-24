@echo off
setlocal
set "ROOT=%~dp0"
set "EXE=%ROOT%.venv\Scripts\plpull.exe"
if exist "%EXE%" (
  "%EXE%" %*
  exit /b %ERRORLEVEL%
)
echo plpull: virtual env not found or package not installed.
echo From project root run:
echo   python -m venv .venv
echo   .venv\Scripts\pip install -e .
echo Then use: .venv\Scripts\plpull.exe
echo Or activate: .venv\Scripts\Activate.ps1
exit /b 1
