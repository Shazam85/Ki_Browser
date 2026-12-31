@echo off
chcp 65001 >nul
rem Dong goi thanh KiScan.exe (khong can cai Python tren may dich). Can mang 1 lan de tai PyInstaller.
cd /d "%~dp0"
python -m pip install -q pyinstaller -r requirements-optional.txt
python -m PyInstaller --noconfirm --windowed --name KiScan --add-data "templates;templates" kiscan_app.py
echo.
echo File chay: dist\KiScan\KiScan.exe  (chep ca thu muc dist\KiScan sang may khac)
pause
