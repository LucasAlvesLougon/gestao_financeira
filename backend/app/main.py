from fastapi import FastAPI

app = FastAPI(title="Gestão Financeira")

@app.get("/health")
def health():
    return {"status": "OK"}