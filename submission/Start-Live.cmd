@echo off
powershell.exe -NoLogo -NoProfile -File "%~dp0Start-Live.ps1" %*
exit /b %errorlevel%
