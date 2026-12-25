@echo off
rem Windows launcher for bin\design-sensei (cmd.exe and PowerShell find .cmd files on PATH).
setlocal
rem Never run a py.bat or python.cmd that happens to sit in the current folder.
set "NoDefaultCurrentDirectoryInExePath=1"
where $PATH:py >nul 2>nul
if errorlevel 1 goto python
py -3 "%~dp0design-sensei" %*
exit /b %errorlevel%
:python
python "%~dp0design-sensei" %*
exit /b %errorlevel%
