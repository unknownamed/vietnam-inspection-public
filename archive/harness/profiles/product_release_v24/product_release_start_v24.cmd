@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0product_release_launcher_v24.ps1" -Action Start %*
exit /b %errorlevel%
