@echo off
REM Installa l'eseguibile e lo rende richiamabile da qualsiasi prompt.
REM Uso:  installa_windows.bat [nome]      (default: mytool)
setlocal
set "NOME=%~1"
if "%NOME%"=="" set "NOME=mytool"
set "DEST=%LOCALAPPDATA%\Programs\%NOME%"
if not exist "%~dp0%NOME%.exe" (
  echo Non trovo %NOME%.exe accanto a questo file.
  pause & exit /b 1
)
mkdir "%DEST%" 2>nul
copy /Y "%~dp0%NOME%.exe" "%DEST%\" >nul
powershell -NoProfile -Command "$d='%DEST%'; $p=[Environment]::GetEnvironmentVariable('Path','User'); if(-not $p){$p=''}; if(($p -split ';') -notcontains $d){[Environment]::SetEnvironmentVariable('Path',(($p.TrimEnd(';')+';'+$d).TrimStart(';')),'User')}"
echo.
echo Installato! Chiudi e riapri il prompt dei comandi, poi scrivi:  %NOME% --version
pause
