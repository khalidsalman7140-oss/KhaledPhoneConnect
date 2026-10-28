@echo off
chcp 65001 >nul
cd /d "%~dp0"
where gradle >nul 2>nul
if not errorlevel 1 (
  gradle wrapper --gradle-version 8.7
)
if exist gradlew.bat (
  call gradlew.bat assembleDebug
  echo.
  echo ملف APK الناتج:
  echo %~dp0app\build\outputs\apk\debug\app-debug.apk
) else (
  echo لم يتم العثور على Gradle Wrapper.
  echo الأسهل: ثبّت Android Studio ثم:
  echo   File - Open - اختر مجلد android
  echo   Build - Build Bundle(s)/APK(s) - Build APK(s)
  echo وستحصل على app-debug.apk في app\build\outputs\apk\debug\
)
pause
