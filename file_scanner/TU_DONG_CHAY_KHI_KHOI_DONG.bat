@echo off
rem Mo KiScan (thu nho) moi khi dang nhap Windows de lich trong ung dung luon chay.
cd /d "%~dp0"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\KiScan.lnk');$s.TargetPath='%~dp0CHAY_KISCAN.bat';$s.WorkingDirectory='%~dp0';$s.WindowStyle=7;$s.Save()"
echo Da them KiScan vao Startup.
pause
