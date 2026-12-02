#!/bin/bash
# macOS: bu dosyaya cift tikla. Ilk acilista gerekli paketleri kurar,
# uygulamayi baslatir ve tarayicida panelı acar.
cd "$(dirname "$0")"

echo "IPTrace baslatiliyor..."
python3 -m pip install --quiet -r requirements.txt 2>/dev/null

# Panel sifresi — degistirmek istersen burayi duzenle
export IPTRACE_PASSWORD="iptrace123"
export PORT=8000

python3 app.py &
SRV=$!
sleep 3
open "http://localhost:8000"
echo ""
echo "Panel: http://localhost:8000   (sifre: $IPTRACE_PASSWORD)"
echo "Durdurmak icin bu pencereyi kapat."
wait $SRV
