@echo off
chcp 65001 >nul
title Cer3erusCompressVideo - Create Shortcuts

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0CreateShortcuts.ps1"
if errorlevel 1 (
    echo Shortcut creation failed.
) else (
    echo.
    echo Copy Cer3erusCompressVideo.lnk into the folder containing your videos.
)

pause
