@echo off
powershell.exe -NoLogo -NoProfile -File "%~dp0Start.ps1" %*
exit /b %errorlevel%
