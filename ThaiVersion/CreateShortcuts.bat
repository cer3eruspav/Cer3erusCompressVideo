@echo off
chcp 65001 >nul
title Cer3erusCompressVideo - สร้าง Shortcut

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0CreateShortcuts.ps1"
if errorlevel 1 (
    echo สร้าง Shortcut ไม่สำเร็จ
) else (
    echo.
    echo คัดลอก Cer3erusCompressVideo.lnk ไปไว้ในโฟลเดอร์วิดีโอได้เลย
)

pause
