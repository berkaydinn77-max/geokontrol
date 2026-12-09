@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo GEOKONTROL hesap kontrolü
echo.

rem Guncelleme kontrolu durdurmaz. Yeni kayit varsa paketi kur.
set "OLD="
set "NEW="
where git >nul 2>&1
if errorlevel 1 (
  echo Uyarı: Git bulunamadı. Mevcut sürümle devam ediliyor.
  goto afterpull
)
for /f %%H in ('git rev-parse HEAD 2^>nul') do set "OLD=%%H"
git pull --ff-only origin main
if errorlevel 1 (
  echo Uyarı: Güncelleme alınamadı. Mevcut sürümle devam ediliyor.
  goto afterpull
)
for /f %%H in ('git rev-parse HEAD 2^>nul') do set "NEW=%%H"
if not "%OLD%"=="%NEW%" (
  echo Yeni sürüm kuruluyor...
  py -3.13 -m pip install -e . -q
  if errorlevel 1 (
    echo Uyarı: Kurulum tamamlanamadı. Mevcut kurulumla devam ediliyor.
  )
)

:afterpull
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
