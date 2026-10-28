@echo off
chcp 65001 >nul
cd /d "%~dp0"
REM يتطلب Inno Setup 6 (أداة واحدة، مجانية): https://jrsoftware.org/isdl.php
where iscc >nul 2>nul
if errorlevel 1 (
  echo [خطأ] Inno Setup غير مثبت.
  echo ثبّته من https://jrsoftware.org/isdl.php ثم أعد تشغيل هذا الملف.
  echo أو استخدم نسخة Portable وضع iscc.exe في PATH.
  pause
  exit /b 1
)
if not exist dist\KhaledPhoneConnect.exe (
  echo لم يتم العثور على dist\KhaledPhoneConnect.exe - شغّل build_exe.bat أولاً.
  pause
  exit /b 1
)
iscc installer\KhaledPhoneConnect.iss
echo.
echo ============================================
echo ملف التثبيت النهائي:
echo %~dp0installer\Output\KhaledPhoneConnect-Setup.exe
echo ============================================
pause
