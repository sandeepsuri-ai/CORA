from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import get_settings


def test_static_frontend_uses_spa_fallback_without_masking_api_404(
    monkeypatch, tmp_path: Path
) -> None:
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text("<h1>CORA</h1>", encoding="ascii")
    monkeypatch.setenv("CORA_STATIC_DIR", str(static_dir))
    get_settings.cache_clear()

    with TestClient(create_app(f"sqlite:///{(tmp_path / 'static.db').as_posix()}")) as client:
        assert client.get("/").text == "<h1>CORA</h1>"
        assert client.get("/demo").text == "<h1>CORA</h1>"
        assert client.get("/api/v1/not-a-route").status_code == 404

    get_settings.cache_clear()