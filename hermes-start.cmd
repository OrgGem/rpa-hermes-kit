@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0hermes-start.ps1" %*
if errorlevel 1 pause
