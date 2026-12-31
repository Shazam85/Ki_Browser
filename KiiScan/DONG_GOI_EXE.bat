@echo off
chcp 65001 >nul
rem Dong goi thanh KiiScan.exe (khong can cai Python tren may dich). Can mang 1 lan de tai PyInstaller.
cd /d "%~dp0"
python -m pip install -q pyinstaller -r requirements-optional.txt
python build_exe.py --zip
echo.
echo File chay: dist\KiiScan\KiiScan.exe  (chep ca thu muc dist\KiiScan, hoac file dist\KiiScan-Windows-x64.zip, sang may khac)
pause
