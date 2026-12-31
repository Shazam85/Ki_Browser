@echo off
chcp 65001 >nul
title Cai dat KiiScan
cd /d "%~dp0"
echo ==== CAI DAT KIISCAN ====
where python >nul 2>nul
if errorlevel 1 (
  echo [!] Chua co Python. Hay cai Python 3.10+ tu https://www.python.org/downloads/
  echo     Nho tick "Add python.exe to PATH" va "tcl/tk and IDLE" khi cai.
  pause
  exit /b 1
)
python -c "import tkinter" 2>nul || (echo [!] Python thieu tkinter - cai lai Python, chon tcl/tk and IDLE & pause & exit /b 1)
echo [1/3] Python da san sang.
echo [2/3] Cai thu vien tuy chon: xuat PDF, doc PDF, anh, Claude - bo qua neu may khong co mang...
python -m pip install --user -q -r requirements-optional.txt 2>nul && echo     OK || echo     Bo qua - van chay offline binh thuong
echo [3/3] Tao loi tat tren Desktop...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\KiiScan.lnk');$s.TargetPath='%~dp0CHAY_KIISCAN.bat';$s.WorkingDirectory='%~dp0';$s.WindowStyle=7;$s.Save()"
echo.
echo Xong! Mo KiiScan bang loi tat "KiiScan" tren Desktop hoac CHAY_KIISCAN.bat
pause
