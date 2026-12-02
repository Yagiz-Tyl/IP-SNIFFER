@echo off
REM Windows: bu dosyaya cift tikla.
cd /d "%~dp0"
echo IPTrace baslatiliyor...
python -m pip install --quiet -r requirements.txt
set IPTRACE_PASSWORD=iptrace123
start "" http://localhost:8000
echo Panel: http://localhost:8000   (sifre: %IPTRACE_PASSWORD%)
python app.py
pause
