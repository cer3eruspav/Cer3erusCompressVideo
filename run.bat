@echo off
chcp 65001 >nul
title Cer3erusCompressVideo
set "SCRIPT_DIR=%~dp0"

py -3 "%SCRIPT_DIR%Main.py" %*
if errorlevel 1 echo Cer3erusCompressVideo finished with an error.