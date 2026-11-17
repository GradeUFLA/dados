#!/usr/bin/env bash
set -euo pipefail
echo ""
echo "[1/4] Rodando main.py ..."
python3 main.py
echo ""
echo "[2/4] Rodando main_horario.py ..."
python3 main_horario.py
echo ""
echo "[3/4] Compactando JSONs da pasta data/ ..."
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
echo "[4/4] Gerando CSVs do site (saida_site/) ..."
# Use PERIODO=2026/2 ./run.sh para escolher o período; o padrão é o mais recente.
python3 gerar_csv_site.py ${PERIODO:+--periodo "$PERIODO"}
echo ""
echo "========================================"
echo "  Pipeline concluído!"
echo "  Backup dos JSONs: ${ZIP_NAME}"
echo "  CSVs do site:     saida_site/courses.csv e saida_site/subjects.csv"
echo "  Detalhes:         saida_site/RESUMO.txt"
echo "========================================"