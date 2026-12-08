"""Serve o frontend (build do Vite) junto com a API, num único serviço.

A API fica sob `/api` e o restante das rotas devolve os arquivos estáticos, com
fallback para `index.html` (o React Router cuida das telas no navegador). Assim
o navegador fala com uma origem só: não há CORS nem `VITE_API_URL`.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

API_PREFIX = "/api"


class SPAStaticFiles(StaticFiles):
    """Arquivos estáticos; qualquer rota desconhecida cai no index.html."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
            # Um arquivo que parece de verdade (ex.: /assets/x.js) e não existe
            # deve dar 404, não uma página HTML no lugar do script.
            if Path(path).suffix:
                raise
            return await super().get_response("index.html", scope)


def mount_frontend(api: FastAPI, static_dir: str | None) -> FastAPI:
    """Devolve a aplicação a servir: a própria API, ou API + frontend se houver build."""
    if not static_dir or not (Path(static_dir) / "index.html").is_file():
        return api

    root = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    root.mount(API_PREFIX, api)
    root.mount("/", SPAStaticFiles(directory=static_dir, html=True), name="frontend")
    return root
