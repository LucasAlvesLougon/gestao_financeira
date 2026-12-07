#!/usr/bin/env bash
# Inicia a aplicação localmente: backend (FastAPI) + frontend (Vite).
# Uso: ./iniciar.sh   (Ctrl+C encerra os dois)
# Portas podem ser trocadas: BACKEND_PORT=8001 FRONTEND_PORT=5174 ./iniciar.sh

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

command -v uv >/dev/null || { echo "Erro: 'uv' não encontrado. Instale em https://docs.astral.sh/uv/"; exit 1; }
command -v npm >/dev/null || { echo "Erro: 'npm' (Node.js) não encontrado."; exit 1; }

echo "==> Preparando backend"
cd "$RAIZ/backend"
uv sync --quiet
uv run alembic upgrade head

echo "==> Preparando frontend"
cd "$RAIZ/frontend"
if [ ! -d node_modules ]; then
  npm install
fi

PIDS=()
encerrar() {
  echo
  echo "Encerrando..."
  for pid in "${PIDS[@]:-}"; do
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap encerrar EXIT INT TERM

echo "==> Iniciando backend em http://localhost:$BACKEND_PORT"
(cd "$RAIZ/backend" && exec uv run uvicorn app.main:app --port "$BACKEND_PORT") &
PIDS+=($!)

echo "==> Iniciando frontend em http://localhost:$FRONTEND_PORT"
(cd "$RAIZ/frontend" && API_PROXY_TARGET="http://localhost:$BACKEND_PORT" exec npx vite --port "$FRONTEND_PORT" --strictPort) &
PIDS+=($!)

echo
echo "Aplicação: http://localhost:$FRONTEND_PORT   (API: http://localhost:$BACKEND_PORT/docs)"
echo "Ctrl+C para encerrar."

# Se qualquer um dos dois cair, encerra tudo.
wait -n
