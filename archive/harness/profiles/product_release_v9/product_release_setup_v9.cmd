@echo off
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0product_release_launcher_v9.ps1" -Action Setup -InstallationRegistration "%~1"
