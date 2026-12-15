@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
set "GAME=%~1"
if "%GAME%"=="" set "GAME=%~dp0assets\game"

set "PY="
call :try "py -3"
call :try "py"
call :try "python"
call :try "%CONDA_PREFIX%\python.exe"
call :try "%USERPROFILE%\miniconda3\python.exe"
call :try "%USERPROFILE%\anaconda3\python.exe"
call :try "C:\Users\ThinkPad\miniconda3\python.exe"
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
