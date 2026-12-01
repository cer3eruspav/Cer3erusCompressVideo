@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0clear_pending_queue.ps1"
if errorlevel 1 echo Failed to clear the pending queue.
pause
