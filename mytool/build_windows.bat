@echo off
REM Crea l'eseguibile per Windows.   Uso:  build_windows.bat [nome]
REM Serve Python installato da python.org (con "Add to PATH" spuntato).
setlocal
set "NOME=%~1"
if "%NOME%"=="" set "NOME=mytool"
py -m pip install --upgrade pyinstaller || goto :errore
py -m PyInstaller --onefile --console --name "%NOME%" mytool.py || goto :errore
copy /Y "dist\%NOME%.exe" "%NOME%.exe" >nul
echo.
echo FATTO: ora hai %NOME%.exe. Usa installa_windows.bat %NOME% per installarlo.
pause
exit /b 0
:errore
echo Qualcosa e' andato storto. Controlla che Python sia installato.
pause
exit /b 1
