@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

set "HEDEF=%~dp0arayuz.bat"
set "KLASOR=%~dp0"
set "IKON=%~dp0geokontrol.ico"

if not exist "%HEDEF%" (
  echo arayuz.bat bulunamadı.
  echo Bu dosya geokontrol klasöründe durmalıdır.
  echo.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $d = [Environment]::GetFolderPath('Desktop'); $yol = Join-Path $d 'GeoKontrol.lnk'; $s = (New-Object -ComObject WScript.Shell).CreateShortcut($yol); $s.TargetPath = $env:HEDEF; $s.WorkingDirectory = $env:KLASOR.TrimEnd([char]92); $s.WindowStyle = 1; $s.Description = 'GEOKONTROL'; if (Test-Path -LiteralPath $env:IKON) { $s.IconLocation = $env:IKON + ',0' }; $s.Save(); Write-Output $yol"

if errorlevel 1 (
  echo Kısayol oluşturulamadı.
  echo.
  pause
  exit /b 1
)

echo.
echo Masaüstünde GeoKontrol simgesi oluştu.
echo Bundan sonra programa o simgeyle girin.
echo.
pause
endlocal
