@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo GEOKONTROL güncelleme
echo Bu pencere programı internetten alır ve kurar.
echo.

set "GITCMD="
where git >nul 2>&1
if not errorlevel 1 (
  set "GITCMD=git"
) else if exist "%ProgramFiles%\Git\cmd\git.exe" (
  set "GITCMD=%ProgramFiles%\Git\cmd\git.exe"
)
if not defined GITCMD (
  echo Git bulunamadı.
  echo Önce Git for Windows kurun: https://git-scm.com/download/win
  echo Kurulumdan sonra bu dosyaya yeniden çift tıklayın.
  echo.
  pause
  exit /b 1
)

echo [1/2] Yeni sürüm alınıyor ^(git pull^)...
"%GITCMD%" pull --ff-only origin main
if errorlevel 1 (
  echo.
  echo Güncelleme alınamadı.
  echo İnternet bağlantısını ve GitHub oturumunu kontrol edin.
  echo Ayrıntı yukarıdaki yazıdadır.
  echo.
  pause
  exit /b 1
)

echo.
echo [2/2] Program kuruluyor...
set "PY="
python --version >nul 2>&1
if not errorlevel 1 (
  set "PY=python"
) else (
  py -3.13 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3.13"
)
if not defined PY (
  echo.
  echo Python bulunamadı. Microsoft Store'dan Python 3.13 kurun.
  echo python --version komutu çalışmalıdır.
  echo.
  pause
  exit /b 1
)

%PY% -m pip install -e .
if errorlevel 1 (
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
