@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo GEOKONTROL hesap kontrolü
echo.

set "PDF=%~1"
if "%PDF%"=="" (
  echo Geoteknik rapor PDF dosyasını bu pencereye sürükleyip Enter'a basın
  echo veya dosyanın tam yolunu yapıştırın.
  set /p PDF=PDF: 
)

if "%PDF%"=="" (
  echo Dosya verilmedi.
  echo.
  pause
  exit /b 1
)

set "PDF=%PDF:"=%"

if not exist "%PDF%" (
  echo Dosya bulunamadı:
  echo %PDF%
  echo.
  pause
  exit /b 1
)

for %%I in ("%PDF%") do set "OUT=%%~dpIkontrol.html"

echo Kontrol çalışıyor...
echo Çıktı: %OUT%
echo.

set "RAN=0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3.13 -m geokontrol kontrol --geoteknik "%PDF%" -o "%OUT%"
  if not errorlevel 1 set "RAN=1"
  if errorlevel 2 set "RAN=1"
)
if "%RAN%"=="0" (
  echo py -3.13 kullanılamadı. python deneniyor...
  where python >nul 2>&1
  if errorlevel 1 (
    echo Python bulunamadı. Önce guncelle.bat çalıştırın.
    echo.
    pause
    exit /b 1
  )
  python -m geokontrol kontrol --geoteknik "%PDF%" -o "%OUT%"
)

if not exist "%OUT%" (
  echo.
  echo Rapor oluşmadı. Yukarıdaki hata yazısını okuyun.
  echo.
  pause
  exit /b 1
)

echo.
echo Rapor hazır. Tarayıcıda açılıyor.
start "" "%OUT%"
echo.
pause
endlocal
