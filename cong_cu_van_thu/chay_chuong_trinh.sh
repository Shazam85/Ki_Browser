#!/usr/bin/env sh
cd "$(dirname "$0")"
python3 -c "import docx, openpyxl, PIL, anthropic" 2>/dev/null || python3 -m pip install --user -r requirements.txt
exec python3 -m vanban "$@"
