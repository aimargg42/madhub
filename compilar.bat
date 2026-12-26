@echo off
rem Genera dist\MadHub.exe. Necesita Python 3.10 o posterior.
cd /d "%~dp0"
py -3 -m venv .venv || goto fallo
.venv\Scripts\python -m pip install -r requirements.txt || goto fallo
.venv\Scripts\python -m PyInstaller --clean --noconfirm MadHub.spec || goto fallo
echo.
echo Listo: %cd%\dist\MadHub.exe
pause
exit /b 0
:fallo
echo.
echo No se ha podido generar el programa. Mira el mensaje de arriba.
pause
exit /b 1
