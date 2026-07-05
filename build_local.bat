@echo off
chcp 65001 >nul
python -m pip install -r requirements.txt
pyinstaller --noconsole --onefile --name ProtocolSobesednik main.py
pause
