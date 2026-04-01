import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator
from starlette.background import BackgroundTask
import uvicorn
from typing import List, Literal
from map import create_permit_boundary_map, init_driver_pool, shutdown_driver_pool
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("map-sketcher")

REQUEST_TIMEOUT_SECONDS = 30
MAX_COORDINATES = 10_000


@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.get_event_loop().run_in_executor(None, init_driver_pool)
    logger.info("Application started")
    yield
    shutdown_driver_pool()
    logger.info("Application shut down")


app = FastAPI(title="Map Sketcher", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = uuid.uuid4().hex[:8]
    logger.info("request_id=%s method=%s path=%s", request_id, request.method, request.url.path)
    request.state.request_id = request_id
    response = await call_next(request)
    logger.info("request_id=%s status=%s", request_id, response.status_code)
    return response


class CoordinatesRequest(BaseModel):
    coordinates: List[List[float]]
    tile_provider: Literal["street", "satellite"] = "street"

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, v):
        if len(v) < 3:
            raise ValueError("At least 3 coordinates are required to form a polygon")
        if len(v) > MAX_COORDINATES:
            raise ValueError(f"Too many coordinates (max {MAX_COORDINATES})")
        for i, coord in enumerate(v):
            if len(coord) != 2:
                raise ValueError(f"Coordinate at index {i} must have exactly 2 values [lat, lon]")
            lat, lon = coord
            if not (-90 <= lat <= 90):
                raise ValueError(f"Latitude at index {i} out of range [-90, 90]: {lat}")
            if not (-180 <= lon <= 180):
                raise ValueError(f"Longitude at index {i} out of range [-180, 180]: {lon}")
        return v


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


def _cleanup_file(path: str):
    try:
        os.remove(path)
    except OSError:
        pass


@app.post("/map-generation")
async def generate_map(data: CoordinatesRequest):
    output_filename = f"permit_map_{uuid.uuid4().hex}.png"
    try:
        await asyncio.wait_for(
            asyncio.to_thread(
                create_permit_boundary_map, data.coordinates, output_filename,
                tile_provider=data.tile_provider,
            ),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        return FileResponse(
            output_filename,
            media_type="image/png",
            background=BackgroundTask(_cleanup_file, output_filename),
        )
    except asyncio.TimeoutError:
        _cleanup_file(output_filename)
        logger.error("Map generation timed out for file %s", output_filename)
        raise HTTPException(status_code=504, detail="Map generation timed out")
    except Exception:
        _cleanup_file(output_filename)
        logger.exception("Map generation failed for file %s", output_filename)
        raise HTTPException(status_code=500, detail="Internal server error")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
