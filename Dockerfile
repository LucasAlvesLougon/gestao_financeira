# Imagem única: constrói o frontend (Node) e serve junto com a API (Python).
# Contexto de build: a raiz do repositório.

# --- Estágio 1: build do frontend -------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# VITE_API_URL fica no padrão (/api): front e API compartilham a mesma origem.
RUN npm run build

# --- Estágio 2: API + arquivos estáticos ------------------------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

RUN pip install --no-cache-dir uv

# Dependências primeiro: esta camada só é refeita quando pyproject/uv.lock mudam.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/alembic.ini backend/docker-entrypoint.sh ./
COPY --from=frontend /frontend/dist ./static

RUN chmod +x docker-entrypoint.sh \
    && useradd --system --no-create-home appuser \
    && chown -R appuser /app
USER appuser

ENV PATH="/app/.venv/bin:$PATH" \
    ENVIRONMENT=production \
    STATIC_DIR=/app/static \
    PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health/ready' % os.environ.get('PORT', '8000'), timeout=3)"]

ENTRYPOINT ["./docker-entrypoint.sh"]
