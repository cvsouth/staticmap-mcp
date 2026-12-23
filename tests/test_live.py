"""Checks the real tile servers. Run with: uv run pytest -m live"""

from pathlib import Path
from unittest.mock import patch

import pytest
import requests

from staticmap_mcp.render import BASEMAPS
from staticmap_mcp.server import render_route_map

pytestmark = pytest.mark.live

ROUTE = [[-17.1, 28.1], [-17.2, 28.2], [-17.3, 28.15]]


@pytest.mark.parametrize("basemap", BASEMAPS)
def test_downloads_once_then_uses_the_cache(cache_dir: Path, tmp_path: Path, basemap: str) -> None:
    def render(name: str) -> bytes:
        path = str(tmp_path / name)
        render_route_map(ROUTE, path, basemap=basemap, width=300, height=300)  # type: ignore[arg-type]
        return Path(path).read_bytes()

    first = render("first.png")
    assert any(cache_dir.rglob("*"))
    with patch.object(requests.adapters.HTTPAdapter, "send", side_effect=AssertionError("fetched")):
        assert render("second.png") == first
