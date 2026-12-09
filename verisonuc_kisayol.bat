@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

set "HEDEF=%~dp0verisonuc.bat"
set "MASA=%USERPROFILE%\Desktop"
if not exist "%MASA%" set "MASA=%USERPROFILE%\OneDrive\Desktop"
if not exist "%MASA%" (
  echo Masaüstü klasörü bulunamadı.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -COM WScript.Shell).CreateShortcut('%MASA%\VeriSonuç.lnk'); $s.TargetPath='%HEDEF%'; $s.WorkingDirectory='%~dp0'; $s.Description='Veri raporu özeti'; $s.Save()"
if errorlevel 1 (
  echo Kısayol oluşturulamadı.
  pause
  exit /b 1
)
echo Masaüstüne VeriSonuç kısayolu kondu.
echo.
pause
endlocal
