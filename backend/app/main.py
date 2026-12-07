from fastapi import FastAPI

from app.routers import (
    accounts,
    auth,
    categories,
    export,
    recurring_rules,
    reports,
    transactions,
)

app = FastAPI(title="Gestão Financeira")

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(categories.router)
app.include_router(transactions.router)
app.include_router(recurring_rules.router)
app.include_router(reports.router)
app.include_router(export.router)


@app.get("/health")
def health():
    return {"status": "OK"}