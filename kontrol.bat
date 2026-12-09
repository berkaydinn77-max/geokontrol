@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo GEOKONTROL hesap kontrolü
echo.

rem python --version calisirsa py hic cagrilmaz. py bu bilgisayarda asili kalabiliyor.
set "PY="
python --version >nul 2>&1
if not errorlevel 1 (
  set "PY=python"
) else (
  py -3.13 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3.13"
)

set "GITCMD="
where git >nul 2>&1
if not errorlevel 1 (
  set "GITCMD=git"
) else if exist "%ProgramFiles%\Git\cmd\git.exe" (
  set "GITCMD=%ProgramFiles%\Git\cmd\git.exe"
)

if not defined GITCMD (
  echo Uyarı: Git bulunamadı. Güncelleme atlandı. Mevcut sürümle devam ediliyor.
  goto afterpull
)

set "OLD="
del "%TEMP%\geokontrol-head.txt" >nul 2>&1
"%GITCMD%" rev-parse HEAD > "%TEMP%\geokontrol-head.txt" 2>nul
<"%TEMP%\geokontrol-head.txt" set /p OLD=

"%GITCMD%" pull --ff-only origin main
if errorlevel 1 (
  echo Uyarı: Güncelleme alınamadı. Mevcut sürümle devam ediliyor.
  goto afterpull
)

set "NEW="
del "%TEMP%\geokontrol-head.txt" >nul 2>&1
"%GITCMD%" rev-parse HEAD > "%TEMP%\geokontrol-head.txt" 2>nul
<"%TEMP%\geokontrol-head.txt" set /p NEW=
if not "%OLD%"=="%NEW%" (
  if not defined PY (
    echo Uyarı: Python bulunamadı. Kurulum atlandı. Mevcut sürümle devam ediliyor.
  ) else (
    echo Yeni sürüm kuruluyor...
    %PY% -m pip install -e . -q
    if errorlevel 1 (
      echo Uyarı: Kurulum tamamlanamadı. Mevcut kurulumla devam ediliyor.
    )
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

if not defined PY (
  echo Python bulunamadı. Microsoft Store'dan Python 3.13 kurun.
  echo python --version komutu çalışmalıdır.
  echo.
  pause
  exit /b 1
)

echo Kontrol çalışıyor...
echo Çıktı: %OUT%
echo.

%PY% -m geokontrol kontrol --geoteknik "%PDF%" -o "%OUT%"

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
