@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install pyinstaller
if errorlevel 1 goto error
py -3 -m PyInstaller --noconfirm --clean --onedir --console --name TSTallyLAN gui.py
if errorlevel 1 goto error
echo.
echo Ready: dist\TSTallyLAN\TSTallyLAN.exe
echo Keep the entire dist\TSTallyLAN folder together.
pause
exit /b 0
:error
echo.
echo Build failed. See the error above.
pause
exit /b 1
