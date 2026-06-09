#!/usr/bin/env bash
set -euo pipefail
echo ""
echo "[1/3] Rodando main.py ..."
python3 main.py
echo ""
echo "[2/3] Rodando main_horario.py ..."
python3 main_horario.py
echo ""
echo "[3/3] Compactando JSONs da pasta data/ ..."
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
ZIP_NAME="data/dados_sig_${TIMESTAMP}.zip"
if command -v zip &> /dev/null; then
    zip -j "${ZIP_NAME}" data/*.json
else
    echo "AVISO: 'zip' não encontrado. Usando tar.gz ..."
    ZIP_NAME="data/dados_sig_${TIMESTAMP}.tar.gz"
    tar -czf "${ZIP_NAME}" -C data $(ls data/*.json | sed 's|data/||')
fi
echo ""
echo "========================================"
echo "  Pipeline concluído!"
echo "  Arquivo gerado: ${ZIP_NAME}"
echo "========================================"