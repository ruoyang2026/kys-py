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
call :try "D:\Programs\Python\Python311\python.exe"
if not defined PY (
    echo [kys-py] pygame-ce not found.
    echo Please run: python -m pip install pygame-ce numpy
    echo Then double-click run.bat again.
    pause
    exit /b 1
)

%PY% main.py "%GAME%"
if errorlevel 1 (
    echo.
    echo [kys-py] game exited with error code %errorlevel%
    pause
)
exit /b 0

:try
if defined PY exit /b 0
if "%~1"=="" exit /b 0
if not exist "%~1" (
    %~1 -c "import pygame" >nul 2>nul
) else (
    "%~1" -c "import pygame" >nul 2>nul
)
if not errorlevel 1 set "PY=%~1"
exit /b 0
