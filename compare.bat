@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist out mkdir out
python main.py "E:\ai-ad\gamer\kys-cpp-4in1\game" --shot "out\title_py.png" --frames 30
python tools\cap_win.py "out\title_cpp.png" 8
python tools\shotdiff.py "out\title_cpp.png" "out\title_py.png" "out\diff_title.png"
pause
