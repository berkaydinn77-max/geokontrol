@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

rem python calisirsa py hic cagrilmaz. py bu bilgisayarda asili kalabiliyor.
set "PY=python"
python --version >nul 2>&1
if errorlevel 1 (
  py -3 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3"
)

set "GITCMD="
where git >nul 2>&1
if not errorlevel 1 (
  set "GITCMD=git"
) else if exist "%ProgramFiles%\Git\cmd\git.exe" (
  set "GITCMD=%ProgramFiles%\Git\cmd\git.exe"
)

if not defined GITCMD (
  echo Uyarı: Git bulunamadı. Güncelleme atlandı. Mevcut sürümle açılıyor.
  goto launch
)

set "OLD="
del "%TEMP%\verisonuc-head.txt" >nul 2>&1
"%GITCMD%" rev-parse HEAD > "%TEMP%\verisonuc-head.txt" 2>nul
<"%TEMP%\verisonuc-head.txt" set /p OLD=

"%GITCMD%" pull
if errorlevel 1 (
  echo Uyarı: Güncelleme alınamadı. Mevcut sürümle açılıyor.
  goto launch
)

set "NEW="
del "%TEMP%\verisonuc-head.txt" >nul 2>&1
"%GITCMD%" rev-parse HEAD > "%TEMP%\verisonuc-head.txt" 2>nul
<"%TEMP%\verisonuc-head.txt" set /p NEW=
if not "%OLD%"=="%NEW%" (
  if not defined PY (
    echo Uyarı: Python bulunamadı. Kurulum atlandı.
  ) else (
    echo Yeni sürüm kuruluyor...
    %PY% -m pip install -e . -q
    if errorlevel 1 (
      echo Uyarı: Kurulum tamamlanamadı. Mevcut kurulumla açılıyor.
    )
  )
)

:launch
where pythonw >nul 2>&1
if not errorlevel 1 (
  start "" pythonw -m verisonuc
  goto end
)
if not defined PY (
  echo Python bulunamadı. Microsoft Store'dan Python 3.13 kurun.
  echo python --version komutu çalışmalıdır.
  echo.
  pause
  exit /b 1
)
%PY% -m verisonuc
if errorlevel 1 (
  echo VeriSonuç açılamadı.
  pause
  exit /b 1
)
:end
endlocal
