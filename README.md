# Map Sketcher

A containerised service that generates map images with polygon boundaries from a set of coordinates. Built with FastAPI, Folium, and headless Chromium.

## Prerequisites

- Docker

## Quick Start

```bash
make build
make start
make health
```

The API is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

## API

### `GET /health`

```json
{"status": "healthy"}
```

### `POST /map-generation`

Generates a PNG map image with a polygon boundary drawn from the provided coordinates.

**Request body:**

```json
{
  "coordinates": [
    [41.38098, 2.12228],
    [41.38098, 2.12328],
    [41.38018, 2.12328],
    [41.38018, 2.12228]
  ],
  "tile_provider": "street"
}
```

| Field | Type | Default | Description |
|---|---|---|---|
| `coordinates` | `[[lat, lon], ...]` | required | 3 to 10,000 coordinate pairs |
| `tile_provider` | `"street"` or `"satellite"` | `"street"` | Map style |

- **street** — CartoDB Voyager (open, no API key required)
- **satellite** — Esri World Imagery

The polygon is auto-closed if the last point differs from the first.

**Response:** `image/png`

**Example:**

```bash
curl -X POST http://localhost:8000/map-generation \
  -H "Content-Type: application/json" \
  -d '{"coordinates":[[41.38098,2.12228],[41.38098,2.12328],[41.38018,2.12328],[41.38018,2.12228]],"tile_provider":"satellite"}' \
  --output map.png
```

## Makefile

| Target | Description |
|---|---|
| `make build` | Build the Docker image |
| `make start` | Start the container (auto-builds if needed) |
| `make stop` | Stop and remove the container |
| `make restart` | Stop + start |
| `make logs` | Tail container logs |
| `make status` | Show container status |
| `make health` | Hit the health endpoint |
| `make test` | Send a sample request, save to test_output.png |
| `make clean` | Stop container, remove image, delete artefacts |

## Project Structure

```
app/
  main.py          # FastAPI application and request handling
  map.py           # Map rendering with Folium and headless Chromium
  Dockerfile       # Container image definition
  startup.sh       # Entrypoint script
  requirements.txt # Python dependencies
Makefile           # Build, run, and test automation
```
