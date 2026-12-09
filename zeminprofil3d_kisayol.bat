@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

set "HEDEF=%~dp0zeminprofil3d.bat"
set "KLASOR=%~dp0"

if not exist "%HEDEF%" (
  echo zeminprofil3d.bat bulunamadı.
  echo Bu dosya geokontrol klasöründe durmalıdır.
  echo.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $d = [Environment]::GetFolderPath('Desktop'); $yol = Join-Path $d 'ZeminProfil3D.lnk'; $s = (New-Object -ComObject WScript.Shell).CreateShortcut($yol); $s.TargetPath = $env:HEDEF; $s.WorkingDirectory = $env:KLASOR.TrimEnd([char]92); $s.WindowStyle = 1; $s.Description = 'ZeminProfil3D'; $s.Save(); Write-Output $yol"

if errorlevel 1 (
  echo Kısayol oluşturulamadı.
  echo.
  pause
  exit /b 1
)

echo.
echo Masaüstünde ZeminProfil3D simgesi oluştu.
echo Bundan sonra programa o simgeyle girin.
echo.
pause
endlocal
