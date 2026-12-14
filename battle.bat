@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "GAME=%~1"
if "%GAME%"=="" set "GAME=E:\ai-ad\gamer\kys-cpp-4in1\game"
python main.py "%GAME%" --battle --battle-mode 0 --battle-map 5
