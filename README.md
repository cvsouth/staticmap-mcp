# Static Map MCP Server

An MCP server that draws routes and markers on OpenStreetMap maps and gives you a PNG.

[![Tests](https://github.com/cvsouth/staticmap-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/cvsouth/staticmap-mcp/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

![Example hiking route from Camp Bohinj to Rudno Polje via Triglav](example.png)

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). Add this to your MCP client's config:

```json
{
  "mcpServers": {
    "staticmap": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/cvsouth/staticmap-mcp", "staticmap-mcp"]
    }
  }
}
```

Or, with Claude Code:

```bash
claude mcp add staticmap -- uvx --from git+https://github.com/cvsouth/staticmap-mcp staticmap-mcp
```

No API key is needed. This server is not on PyPI, so keep the `--from` part.

> [!TIP]
> Pair it with [openroute-mcp](https://github.com/vemonet/openroute-mcp), which works out route coordinates from a plain request.

## The tool

`render_route_map` draws a route, zoomed to fit it.

| Argument | |
|---|---|
| `coordinates` (required) | The route as `[longitude, latitude]` pairs, such as `[[-17.1, 28.1], [-17.2, 28.2]]` |
| `output_path` | Where to save the map, ending in `.png`. Leave it out to get the image itself back |
| `markers` | Points to mark, each with `lon`, `lat` and, if you like, a `label` |
| `width`, `height` | Pixels, from 256 to 2048. 800 by 600 unless you say otherwise |
| `line_color`, `line_width` | A colour name or hex code, and pixels. A black line 3 pixels wide unless you say otherwise |
| `basemap` | `osm` (default), `topo` for hiking, `cycle` for cycling, or `humanitarian` |

## Using the maps

- Every map has its credit in the bottom right corner. The map services require it, so leave it in if you crop the image.
- The tiles come from volunteer-run services with their own terms: [OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/), [OpenTopoMap](https://opentopomap.org/about) and [OpenStreetMap France](https://www.openstreetmap.fr/usage/) (`cycle` and `humanitarian`). None of them suits heavy use, and OpenStreetMap France's free service is not for commercial sites.
- Tiles are kept in your user cache folder, under `staticmap-mcp`, for as long as their server allows.

## Development

```bash
git clone https://github.com/cvsouth/staticmap-mcp.git
cd staticmap-mcp
uv run pytest           # offline tests
uv run pytest -m live   # downloads real tiles
```

## License

MIT
