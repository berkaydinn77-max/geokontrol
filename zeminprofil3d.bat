@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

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

set "UYARI_VAR="
if not defined GITCMD (
  echo Uyarı: Git bulunamadı. Güncelleme atlandı. Mevcut sürümle devam ediliyor.
  set "UYARI_VAR=1"
  goto afterpull
)

set "OLD="
del "%TEMP%\zeminprofil3d-head.txt" >nul 2>&1
"%GITCMD%" rev-parse HEAD > "%TEMP%\zeminprofil3d-head.txt" 2>nul
<"%TEMP%\zeminprofil3d-head.txt" set /p OLD=

"%GITCMD%" pull --ff-only origin main > "%TEMP%\zeminprofil3d-pull.txt" 2>&1
if errorlevel 1 (
  echo Uyarı: Güncelleme alınamadı. Mevcut sürümle devam ediliyor.
  type "%TEMP%\zeminprofil3d-pull.txt"
  set "UYARI_VAR=1"
  goto afterpull
)

set "NEW="
del "%TEMP%\zeminprofil3d-head.txt" >nul 2>&1
"%GITCMD%" rev-parse HEAD > "%TEMP%\zeminprofil3d-head.txt" 2>nul
<"%TEMP%\zeminprofil3d-head.txt" set /p NEW=
if not "%OLD%"=="%NEW%" (
  if not defined PY (
    echo Uyarı: Python bulunamadı. Kurulum atlandı. Mevcut sürümle devam ediliyor.
    set "UYARI_VAR=1"
  ) else (
    %PY% -m pip install -e . -q > "%TEMP%\zeminprofil3d-pip.txt" 2>&1
    if errorlevel 1 (
      echo Uyarı: Kurulum tamamlanamadı. Mevcut kurulumla devam ediliyor.
      type "%TEMP%\zeminprofil3d-pip.txt"
      set "UYARI_VAR=1"
    )
  )
)

:afterpull
if not defined PY (
  echo Python bulunamadı. Microsoft Store'dan Python 3.13 kurun.
  echo python --version komutu çalışmalıdır.
  echo.
  pause
  exit /b 1
)

%PY% -c "import zeminprofil3d" > "%TEMP%\zeminprofil3d-import.txt" 2>&1
if errorlevel 1 (
  echo Program açılamadı. Kurulum eksik olabilir.
  type "%TEMP%\zeminprofil3d-import.txt"
  echo.
  echo Şu klasörde şu komutu çalıştırın:
  echo %CD%
  echo %PY% -m pip install -e .
  echo.
  pause
  exit /b 1
)

set "LAUNCH="
if "%PY%"=="python" (
  where pythonw >nul 2>&1
  if not errorlevel 1 set "LAUNCH=pythonw"
)
if not defined LAUNCH if "%PY%"=="python" (
  for /f "delims=" %%I in ('where python 2^>nul') do (
    if not defined LAUNCH if exist "%%~dpIpythonw.exe" set "LAUNCH=%%~dpIpythonw.exe"
  )
)

if defined UYARI_VAR (
  echo.
  echo Pencere birazdan açılacak.
  timeout /t 5 >nul
)

if defined LAUNCH (
  start "" "%LAUNCH%" -m zeminprofil3d %*
) else (
  start "" %PY% -m zeminprofil3d %*
)
endlocal
exit /b 0
