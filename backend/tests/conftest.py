import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.ratelimit import login_limiter
from app import models  # noqa: F401


@pytest.fixture(autouse=True)
def reset_login_limiter():
    """O limitador é global (em memória); cada teste começa sem falhas registradas."""
    login_limiter.clear()
    yield
    login_limiter.clear()


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()

@pytest.fixture
def auth_headers(client):
    def _make(email: str):
        client.post("/auth/register", json={"email": email, "password": "segredo123"})
        login = client.post(
            "/auth/login", data={"username": email, "password": "segredo123"}
        )
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    return _make