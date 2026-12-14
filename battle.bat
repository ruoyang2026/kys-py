@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
set "GAME=%~1"
if "%GAME%"=="" set "GAME=E:\ai-ad\gamer\kys-cpp-4in1\game"

set "PY="
call :try "C:\Users\ThinkPad\miniconda3\python.exe"
call :try "python"
call :try "py -3.13"
call :try "py -3.11"
call :try "py"
if not defined PY (
    echo [battle] pygame not found. Install it with: python -m pip install pygame-ce
    pause
    exit /b 1
)

%PY% main.py "%GAME%" --classic --battle-map 5
exit /b 0

:try
if defined PY exit /b 0
%~1 -c "import pygame" >nul 2>nul
if not errorlevel 1 set "PY=%~1"
exit /b 0
