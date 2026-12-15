@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install pyinstaller
if errorlevel 1 goto error
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name TSTallyLAN gui.py
if errorlevel 1 goto error
echo.
echo Ready: dist\TSTallyLAN.exe
echo This single EXE can be copied to another Windows PC.
pause
exit /b 0
:error
echo.
echo Build failed. See the error above.
pause
exit /b 1
