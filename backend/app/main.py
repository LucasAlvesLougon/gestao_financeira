from fastapi import FastAPI

from app.routers import accounts, auth, categories, transactions

app = FastAPI(title="Gestão Financeira")

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(categories.router)
app.include_router(transactions.router)


@app.get("/health")
def health():
    return {"status": "OK"}