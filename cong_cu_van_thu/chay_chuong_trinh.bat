@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% -c "import docx, openpyxl, PIL, anthropic" 2>nul || (
  echo Dang cai thu vien can thiet lan dau...
  %PY% -m pip install --user -r requirements.txt
)
%PY% -m vanban
pause
