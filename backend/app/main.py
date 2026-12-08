import os

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import CORS_ORIGINS, IS_PRODUCTION
from app.database import get_db
from app.routers import (
    accounts,
    auth,
    categories,
    debts,
    export,
    imports,
    recurring_rules,
    reports,
    transactions,
)
from app.web import mount_frontend

# Em produção a documentação interativa fica desligada: não há motivo para
# expor o mapa completo da API ao público.
app = FastAPI(
    title="Gestão Financeira",
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

# A autenticação usa o cabeçalho Authorization (Bearer), não cookies; por isso
# allow_credentials fica desligado e só as origens declaradas podem chamar a API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(categories.router)
app.include_router(transactions.router)
app.include_router(recurring_rules.router)
app.include_router(reports.router)
app.include_router(export.router)
app.include_router(imports.router)
app.include_router(debts.router)


@app.get("/health")
def health():
    return {"status": "OK"}


@app.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    """Confirma que a API consegue falar com o banco (usado pelo orquestrador)."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Banco de dados indisponível"
        )
    return {"status": "ready"}


# Com um build do frontend em STATIC_DIR (imagem Docker), a API passa a ficar
# sob /api e o mesmo serviço entrega as telas. Sem build, nada muda.
app = mount_frontend(app, os.environ.get("STATIC_DIR"))
