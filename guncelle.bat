@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo GEOKONTROL güncelleme
echo Bu pencere programı internetten alır ve kurar.
echo.

where git >nul 2>&1
if errorlevel 1 (
  echo Git bulunamadı.
  echo Önce Git for Windows kurun: https://git-scm.com/download/win
  echo Kurulumdan sonra bu dosyaya yeniden çift tıklayın.
  echo.
  pause
  exit /b 1
)

echo [1/2] Yeni sürüm alınıyor ^(git pull^)...
git pull --ff-only origin main
if errorlevel 1 (
  echo.
  echo Güncelleme alınamadı.
  echo İnternet bağlantısını ve Origin oturumunu kontrol edin.
  echo Ayrıntı yukarıdaki yazıdadır.
  echo.
  pause
  exit /b 1
)

echo.
echo [2/2] Program kuruluyor...
set "OK=0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3.13 -m pip install -e .
  if not errorlevel 1 set "OK=1"
)
if "%OK%"=="0" (
  echo py -3.13 kullanılamadı. python deneniyor...
  where python >nul 2>&1
  if errorlevel 1 (
    echo Python bulunamadı. Microsoft Store'dan Python 3.13 kurun.
    echo.
    pause
    exit /b 1
  )
  python -m pip install -e .
  if not errorlevel 1 set "OK=1"
)
if "%OK%"=="0" (
  echo.
  echo Kurulum başarısız.
  echo.
  pause
  exit /b 1
)

echo.
echo Güncelleme bitti. Bu pencereyi kapatabilirsiniz.
echo.
pause
endlocal
