#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo ""
echo "[1/5] Verificando Python 3..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERRO: python3 não encontrado. Instale Python 3.10+ e rode novamente." >&2
    exit 1
fi

PYTHON_VERSION="$(python3 - <<'PY'
import sys
print(f"{sys.version_info.major}.{sys.version_info.minor}")
PY
)"
python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("ERRO: Python 3.10+ é necessário.")
PY

echo "Python ${PYTHON_VERSION} OK"

echo ""
echo "[2/5] Criando/reutilizando ambiente virtual .venv..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo ""
echo "[3/5] Instalando/atualizando dependências..."
python -m pip install --upgrade pip
python -m pip install beautifulsoup4 selenium requests

echo ""
echo "[4/5] Garantindo permissão de execução do run.sh..."
if [ ! -f "run.sh" ]; then
    echo "ERRO: run.sh não encontrado em ${PROJECT_DIR}." >&2
    exit 1
fi
chmod +x run.sh

echo ""
echo "[5/5] Executando pipeline completo..."
./run.sh
