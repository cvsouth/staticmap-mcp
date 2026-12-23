import io
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import requests
from PIL import Image
from requests.adapters import BaseAdapter

from staticmap_mcp import render

TILE_COLOR = (170, 211, 223)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class FakeTiles(BaseAdapter):
    """Answers every tile request with a plain tile, and keeps the requests."""

    def __init__(self) -> None:
        super().__init__()
        self.status = 200
        self.requests: list[requests.PreparedRequest] = []
        tile = io.BytesIO()
        Image.new("RGB", (256, 256), TILE_COLOR).save(tile, "PNG")
        self.tile = tile.getvalue()

    def send(self, request: requests.PreparedRequest, **_: Any) -> requests.Response:  # type: ignore[override]
        self.requests.append(request)
        response = requests.Response()
        response.status_code = self.status
        response.request = request
        response.url = request.url or ""
        response._content = self.tile
        return response

    def close(self) -> None: ...

    @property
    def hosts(self) -> Counter[str]:
        return Counter((request.url or "").split("/")[2] for request in self.requests)


@pytest.fixture
def tiles(monkeypatch: pytest.MonkeyPatch) -> FakeTiles:
    fake = FakeTiles()
    session = requests.Session()
    session.headers["User-Agent"] = render.USER_AGENT
    session.mount("https://", fake)
    monkeypatch.setattr(render, "tile_session", lambda: session)
    return fake


@pytest.fixture
def cache_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(render, "user_cache_path", lambda name: tmp_path / name)
    render.tile_session.cache_clear()
    return tmp_path / "staticmap-mcp"
