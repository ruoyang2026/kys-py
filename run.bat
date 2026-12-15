@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "GAME=%~1"
if "%GAME%"=="" set "GAME=%~dp0assets\game"
python main.py "%GAME%"
