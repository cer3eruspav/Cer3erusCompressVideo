@echo off
chcp 65001 >nul
title Cer3erusCompressVideo (Thai)
set "SCRIPT_DIR=%~dp0"

py -3 "%SCRIPT_DIR%Main.py" %*
if errorlevel 1 echo โปรแกรมจบการทำงานพร้อมข้อผิดพลาด
