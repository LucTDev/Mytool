@echo off
REM Uso:  disinstalla_windows.bat [nome]      (default: mytool)
REM Se hai usato "rinomina", scrivi il NUOVO nome.
setlocal
set "NOME=%~1"
if "%NOME%"=="" set "NOME=mytool"
set "DEST=%LOCALAPPDATA%\Programs\%NOME%"
powershell -NoProfile -Command "$d='%DEST%'; $p=[Environment]::GetEnvironmentVariable('Path','User'); if($p){[Environment]::SetEnvironmentVariable('Path',((($p -split ';') | Where-Object { $_ -and $_ -ne $d }) -join ';'),'User')}"
rmdir /S /Q "%DEST%" 2>nul
echo %NOME% disinstallato. (La configurazione in %%APPDATA%%\%NOME% non e' stata cancellata.)
pause
