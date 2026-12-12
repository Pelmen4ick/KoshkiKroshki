@echo off
setlocal
cd /d "%~dp0"
set "KOSHKI_DEBUG=1"
set "LOG=%APPDATA%\KoshkiKroshki\startup.log"
if exist "%LOG%" del /q "%LOG%" >nul 2>nul
echo KOSHKI-KROSHKI DIAGNOSTIC LAUNCH
echo This window stays open. If the game fails, copy all text below.
echo.
if exist "%~dp0KoshkiKroshki_v13_Debug.exe" (
  "%~dp0KoshkiKroshki_v13_Debug.exe"
) else (
  echo ERROR: KoshkiKroshki_v13_Debug.exe is missing.
)
echo.
echo === STARTUP LOG ===
if exist "%LOG%" (
  type "%LOG%"
) else (
  echo No log created. Failure may have happened before Go main().
)
echo.
pause
