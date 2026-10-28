@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  python -m venv venv
)
call venv\Scripts\activate.bat
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "KhaledPhoneConnect" ^
  --icon app\assets\icon.ico ^
  --add-data "app\assets;assets" --paths app ^
  --hidden-import security --hidden-import discovery --hidden-import pc_stream_server ^
  --hidden-import phone_client --hidden-import pairing_server --hidden-import ui_strings ^
  app\main.py
echo.
echo ============================================
echo EXE جاهز في: %~dp0dist\KhaledPhoneConnect.exe
echo ============================================
pause
