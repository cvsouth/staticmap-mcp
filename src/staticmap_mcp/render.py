"""Draws a route, its markers and the map's credit on map tiles."""

import functools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.metadata import version
from typing import Any

import requests
from cachecontrol import CacheControl
from cachecontrol.caches import SeparateBodyFileCache
from PIL import Image, ImageDraw, ImageFont
from platformdirs import user_cache_path
from staticmap import CircleMarker, Line, StaticMap

USER_AGENT = f"staticmap-mcp/{version('staticmap-mcp')} (+https://github.com/cvsouth/staticmap-mcp)"
PADDING = 20

Font = ImageFont.FreeTypeFont | ImageFont.ImageFont


@dataclass(frozen=True)
class Basemap:
    url: str
    credit: str


BASEMAPS = {
    "osm": Basemap(
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "© OpenStreetMap contributors",
    ),
    "topo": Basemap(
        "https://a.tile.opentopomap.org/{z}/{x}/{y}.png",
        "Map data: © OpenStreetMap contributors, SRTM | Map style: © OpenTopoMap (CC-BY-SA)",
    ),
    "cycle": Basemap(
        "https://a.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png",
        "© OpenStreetMap contributors | CyclOSM, hosted by OpenStreetMap France",
    ),
    "humanitarian": Basemap(
        "https://a.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
        "© OpenStreetMap contributors | Humanitarian OSM Team, hosted by OpenStreetMap France",
    ),
}


@dataclass(frozen=True)
class Point:
    lon: float
    lat: float
    label: str = ""


@functools.cache
def tile_session() -> requests.Session:
    """A session that keeps tiles for as long as their server says, as the tile policies ask."""
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    cache = SeparateBodyFileCache(user_cache_path("staticmap-mcp") / "tiles")
    return CacheControl(session, cache=cache)


class TileMap(StaticMap):  # type: ignore[misc]
    def __init__(self, width: int, height: int, basemap: Basemap) -> None:
        super().__init__(
            width,
            height,
            PADDING,
            PADDING,
            url_template=basemap.url,
            tile_request_timeout=20,
            delay_between_retries=1,
        )

    def get(self, url: str, **kwargs: Any) -> tuple[int, bytes]:
        """Called by StaticMap for each tile."""
        response = tile_session().get(url, timeout=kwargs["timeout"])
        return response.status_code, response.content

    def pixel(self, lon: float, lat: float) -> tuple[float, float]:
        """Where a point falls on the image. Only known once the map is rendered."""
        tiles = 2**self.zoom
        x = (lon + 180) / 360 * tiles
        y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * tiles
        return (
            (x - self.x_center) * self.tile_size + self.width / 2,
            (y - self.y_center) * self.tile_size + self.height / 2,
        )


def render(
    route: Sequence[tuple[float, float]],
    markers: Sequence[Point],
    *,
    width: int,
    height: int,
    line_color: str,
    line_width: int,
    basemap: Basemap,
) -> Image.Image:
    """The map as an image. Raises RuntimeError when tiles cannot be downloaded."""
    tile_map = TileMap(width, height, basemap)
    tile_map.add_line(Line(route, line_color, line_width))
    for marker in markers:
        tile_map.add_marker(CircleMarker((marker.lon, marker.lat), "red", 8))
    image: Image.Image = tile_map.render()

    draw = ImageDraw.Draw(image, "RGBA")
    font = _label_font(12)
    for marker in markers:
        if marker.label:
            x, y = tile_map.pixel(marker.lon, marker.lat)
            _draw_label(draw, marker.label, x, y, font, image.size)
    _draw_credit(draw, basemap.credit, image.size)
    return image


def _label_font(size: int) -> Font:
    # Pillow looks for these by name among the system's fonts, on Linux, Windows and macOS.
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _draw_label(
    draw: ImageDraw.ImageDraw, text: str, x: float, y: float, font: Font, size: tuple[int, int]
) -> None:
    """Draws `text` in a box beside the marker at `x`, `y`: on its right, or its left at the edge."""
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    width, height = right - left, bottom - top
    x_max, y_max = size[0] - width - 5, size[1] - height - 5
    x = x + 10 if x + 10 <= x_max else x - 10 - width
    x = max(4, min(x, x_max))
    y = max(4, min(y - height / 2, y_max))
    draw.rectangle((x - 3, y - 3, x + width + 3, y + height + 3), fill="white", outline="gray")
    draw.text((x - left, y - top), text, fill="black", font=font)


def _draw_credit(draw: ImageDraw.ImageDraw, credit: str, size: tuple[int, int]) -> None:
    """Draws the map's credit in the bottom right corner, on two lines where one is too wide."""
    font = ImageFont.load_default(10)
    if draw.textlength(credit, font=font) > size[0] - 8:
        credit = credit.replace(" | ", "\n")
    left, top, right, bottom = draw.textbbox((0, 0), credit, font=font)
    x, y = size[0] - (right - left) - 4, size[1] - (bottom - top) - 4
    draw.rectangle((x - 4, y - 4, *size), fill=(255, 255, 255, 200))
    draw.text((x - left, y - top), credit, fill="black", font=font)
