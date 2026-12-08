from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import mount_frontend


def _api() -> FastAPI:
    api = FastAPI()

    @api.get("/health")
    def health():
        return {"status": "OK"}

    return api


def _dist(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    return str(tmp_path)


def test_sem_build_devolve_a_propria_api(tmp_path):
    api = _api()
    assert mount_frontend(api, None) is api
    assert mount_frontend(api, str(tmp_path)) is api  # pasta sem index.html


def test_api_fica_sob_api_e_frontend_na_raiz(tmp_path):
    client = TestClient(mount_frontend(_api(), _dist(tmp_path)))
    assert client.get("/api/health").json() == {"status": "OK"}
    assert "app" in client.get("/").text
    assert client.get("/assets/app.js").status_code == 200


def test_rota_do_react_cai_no_index(tmp_path):
    client = TestClient(mount_frontend(_api(), _dist(tmp_path)))
    resp = client.get("/transacoes")
    assert resp.status_code == 200
    assert "<html>app</html>" in resp.text


def test_arquivo_inexistente_e_rota_api_inexistente_dao_404(tmp_path):
    client = TestClient(mount_frontend(_api(), _dist(tmp_path)))
    assert client.get("/assets/sumiu.js").status_code == 404
    assert client.get("/api/nao-existe").status_code == 404
    assert client.get("/api/nao-existe").headers["content-type"].startswith("application/json")
