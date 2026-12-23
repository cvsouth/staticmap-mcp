"""The MCP server and its one tool."""

import io
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from PIL import ImageColor
from pydantic import BaseModel, Field

from .render import BASEMAPS, Point, render

# The Web Mercator projection that map tiles use ends here.
MAX_LAT = 85.05

mcp = MCPServer("staticmap", title="Static Map", version=version("staticmap-mcp"))


class Marker(BaseModel):
    lon: Annotated[float, Field(ge=-180, le=180)]
    lat: Annotated[float, Field(ge=-MAX_LAT, le=MAX_LAT)]
    label: str = ""


# A route from GeoJSON may carry a height after each longitude and latitude.
Position = Annotated[list[float], Field(min_length=2, max_length=3)]


@mcp.tool(
    title="Render a route map",
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=True
    ),
    structured_output=False,
)
def render_route_map(
    coordinates: Annotated[
        list[Position],
        Field(
            min_length=2,
            description="The route as [longitude, latitude] pairs: [[-17.1, 28.1], [-17.2, 28.2]]",
        ),
    ],
    output_path: Annotated[
        str | None,
        Field(
            description="Where to save the map, ending in .png. Replaces a file already there. "
            "Leave out to get the image itself back"
        ),
    ] = None,
    markers: Annotated[list[Marker] | None, Field(description="Points to mark and label")] = None,
    width: Annotated[int, Field(ge=256, le=2048, description="Pixels")] = 800,
    height: Annotated[int, Field(ge=256, le=2048, description="Pixels")] = 600,
    line_color: Annotated[
        str, Field(description='Colour name or hex code, such as "red" or "#ff0000"')
    ] = "black",
    line_width: Annotated[int, Field(ge=1, le=30, description="Pixels")] = 3,
    basemap: Annotated[
        Literal["osm", "topo", "cycle", "humanitarian"],
        Field(description="Map style. topo suits hiking and cycle suits cycling"),
    ] = "osm",
) -> str | Image:
    """Draw a route on a map, zoomed to fit it, as a PNG image."""
    route = [(position[0], position[1]) for position in coordinates]
    for lon, lat in route:
        if abs(lon) > 180 or abs(lat) > MAX_LAT:
            raise ToolError(
                f"[{lon}, {lat}] is not on the map. Give each point as [longitude, latitude]."
            )
    try:
        ImageColor.getrgb(line_color)
    except ValueError as error:
        raise ToolError(f"{line_color!r} is not a colour. Use a name or a hex code.") from error

    path = Path(output_path).expanduser().resolve() if output_path else None
    if path and path.suffix.lower() != ".png":
        raise ToolError("output_path must end in .png")

    try:
        image = render(
            route,
            [Point(m.lon, m.lat, m.label) for m in markers or []],
            width=width,
            height=height,
            line_color=line_color,
            line_width=line_width,
            basemap=BASEMAPS[basemap],
        )
    except RuntimeError as error:
        raise ToolError(
            f"Some {basemap} map tiles could not be downloaded. Try again soon, or use another "
            "basemap."
        ) from error

    if path is None:
        png = io.BytesIO()
        image.save(png, "PNG")
        return Image(data=png.getvalue(), format="png")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, "PNG")
    except OSError as error:
        raise ToolError(f"Could not save to {path}: {error.strerror}") from error
    return str(path)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
