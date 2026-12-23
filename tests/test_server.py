"""Calls the tool as an MCP client does, with map tiles faked at the HTTP layer."""

import base64
import io
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.types import CallToolResult, ImageContent, TextContent
from PIL import Image, ImageChops, ImageDraw

from staticmap_mcp.render import BASEMAPS, TileMap, _draw_label, _label_font
from staticmap_mcp.server import mcp

from .conftest import TILE_COLOR, FakeTiles

pytestmark = pytest.mark.anyio

ROUTE = [[-17.1, 28.1], [-17.2, 28.2], [-17.3, 28.15]]
RED = (255, 0, 0)


async def call(**arguments: Any) -> CallToolResult:
    async with Client(mcp, raise_exceptions=True) as client:
        return await client.call_tool("render_route_map", arguments)


async def saved(path: Path, **arguments: Any) -> Image.Image:
    result = await call(output_path=str(path), **arguments)
    assert result.content == [TextContent(type="text", text=str(path.resolve()))]
    assert not result.is_error
    return Image.open(path).convert("RGB")


async def error(**arguments: Any) -> str:
    result = await call(**arguments)
    assert result.is_error
    assert isinstance(result.content[0], TextContent)
    return result.content[0].text


async def test_saves_a_map(tiles: FakeTiles, tmp_path: Path) -> None:
    image = await saved(tmp_path / "new" / "folder" / "map.png", coordinates=ROUTE)
    assert image.size == (800, 600)
    colors = {color for _, color in image.getcolors(maxcolors=1_000_000) or []}
    assert {TILE_COLOR, (0, 0, 0)} <= colors


async def test_returns_the_image_without_a_path(tiles: FakeTiles) -> None:
    result = await call(coordinates=ROUTE, width=1200, height=900)
    [content] = result.content
    assert isinstance(content, ImageContent)
    assert content.mime_type == "image/png"
    assert Image.open(io.BytesIO(base64.b64decode(content.data))).size == (1200, 900)


async def test_accepts_points_with_a_height(tiles: FakeTiles, tmp_path: Path) -> None:
    await saved(tmp_path / "map.png", coordinates=[[-17.1, 28.1, 900.5], [-17.2, 28.2, 1200]])


async def test_marks_and_labels_points(tiles: FakeTiles, tmp_path: Path) -> None:
    def count(image: Image.Image, color: tuple[int, int, int]) -> int:
        return sum(n for n, c in image.getcolors(maxcolors=1_000_000) or [] if c == color)

    points = [{"lon": -17.1, "lat": 28.1}, {"lon": -17.3, "lat": 28.15, "label": "End"}]
    plain = await saved(tmp_path / "plain.png", coordinates=ROUTE)
    marked = await saved(tmp_path / "marked.png", coordinates=ROUTE, markers=points[:1])
    labelled = await saved(tmp_path / "labelled.png", coordinates=ROUTE, markers=points)
    assert count(plain, RED) == 0
    assert 0 < count(marked, RED) < count(labelled, RED)
    white = (255, 255, 255)
    assert count(plain, white) == count(marked, white) < count(labelled, white)


@pytest.mark.parametrize("x", [-50, 100, 290])
@pytest.mark.parametrize("y", [-50, 100, 290])
def test_labels_stay_on_the_image(x: int, y: int) -> None:
    image = Image.new("RGB", (300, 300), TILE_COLOR)
    _draw_label(ImageDraw.Draw(image), "Triglav", x, y, _label_font(12), image.size)
    box = ImageChops.difference(image, Image.new("RGB", image.size, TILE_COLOR)).getbbox()
    assert box is not None
    assert box[0] > 0 and box[1] > 0 and box[2] < 300 and box[3] < 300
    assert not box[0] <= x < box[2], "the label covers its marker"


@pytest.mark.parametrize("basemap", BASEMAPS)
@pytest.mark.parametrize("width", [256, 800])
async def test_credits_the_map(tiles: FakeTiles, tmp_path: Path, basemap: str, width: int) -> None:
    image = await saved(tmp_path / "map.png", coordinates=ROUTE, basemap=basemap, width=width)
    corner = image.crop((width - 100, image.height - 12, width, image.height)).convert("L")
    dark = sum(corner.histogram()[:100])
    assert dark > 50
    assert "© OpenStreetMap contributors" in BASEMAPS[basemap].credit


async def test_requests_name_this_server(tiles: FakeTiles, tmp_path: Path) -> None:
    await saved(tmp_path / "map.png", coordinates=ROUTE)
    assert set(tiles.hosts) == {"tile.openstreetmap.org"}
    assert len(tiles.requests) <= 20
    for request in tiles.requests:
        assert str(request.headers["User-Agent"]).startswith("staticmap-mcp/")


async def test_unavailable_tiles_are_a_tool_error(
    tiles: FakeTiles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("staticmap.staticmap.time.sleep", lambda seconds: None)
    tiles.status = 503
    path = tmp_path / "map.png"
    message = await error(coordinates=ROUTE, output_path=str(path), basemap="topo")
    assert "Some topo map tiles could not be downloaded" in message
    assert not path.exists()


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"coordinates": []}, "at least 2 items"),
        ({"coordinates": [[-17.1, 28.1]]}, "at least 2 items"),
        ({"coordinates": [[-17.1], [1, 2]]}, "at least 2 items"),
        ({"coordinates": [[28.1, -117.1], [28.2, -117.2]]}, "[longitude, latitude]"),
        ({"markers": [{"lon": 1}]}, "Field required"),
        ({"width": 5000}, "less than or equal to 2048"),
        ({"line_color": "blurple"}, "not a colour"),
        ({"basemap": "satellite"}, "'osm'"),
        ({"output_path": "/tmp/.bashrc"}, "must end in .png"),
        ({"output_path": "/dev/null/map.png"}, "Could not save"),
    ],
)
async def test_bad_arguments(tiles: FakeTiles, arguments: dict[str, Any], message: str) -> None:
    assert message in await error(**{"coordinates": ROUTE, **arguments})


def test_pixel_agrees_with_staticmap(tiles: FakeTiles) -> None:
    from staticmap.staticmap import _lat_to_y, _lon_to_x

    tile_map = TileMap(800, 600, BASEMAPS["osm"])
    tile_map.zoom, tile_map.x_center, tile_map.y_center = 12, 1853.2, 1690.7
    for lon, lat in ((-17.1, 28.1), (-17.3, 28.15), (151.2, -33.8)):
        x, y = tile_map.pixel(lon, lat)
        assert round(x) == tile_map._x_to_px(_lon_to_x(lon, 12))
        assert round(y) == tile_map._y_to_px(_lat_to_y(lat, 12))
