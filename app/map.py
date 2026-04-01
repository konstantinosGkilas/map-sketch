import folium
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.support.ui import WebDriverWait
import logging
import os
import time
import uuid
import queue

logger = logging.getLogger("map-sketcher")

POOL_SIZE = 1
SELENIUM_GRID_URL = "http://localhost:4444/wd/hub"
_driver_pool: queue.Queue = queue.Queue(maxsize=POOL_SIZE)

TILE_PROVIDERS = {
    "street": {
        "tiles": "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
        "attr": "CartoDB",
    },
    "satellite": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "attr": "Esri",
    },
}

_TILES_LOADED_JS = """
var tiles = document.querySelectorAll('.leaflet-tile-pane img');
if (tiles.length === 0) return false;
return Array.from(tiles).every(function(img) {
    return img.complete && img.naturalWidth > 0;
});
"""


def _create_driver(width=1200, height=800):
    options = ChromeOptions()
    options.add_argument("--headless")
    options.add_argument(f"--window-size={width},{height}")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Remote(command_executor=SELENIUM_GRID_URL, options=options)


def init_driver_pool():
    for _ in range(POOL_SIZE):
        try:
            _driver_pool.put(_create_driver())
        except Exception:
            logger.exception("Failed to create driver for pool")


def shutdown_driver_pool():
    while not _driver_pool.empty():
        try:
            _driver_pool.get_nowait().quit()
        except Exception:
            pass


def _acquire_driver():
    try:
        return _driver_pool.get_nowait()
    except queue.Empty:
        logger.info("Driver pool empty, creating a new driver")
        return _create_driver()


def _release_driver(driver):
    try:
        _driver_pool.put_nowait(driver)
    except queue.Full:
        driver.quit()


def create_permit_boundary_map(coordinates, output_filename='permit_map.png',
                               width=1200, height=800, tile_provider='street'):
    provider = TILE_PROVIDERS.get(tile_provider, TILE_PROVIDERS["street"])

    if coordinates[0] != coordinates[-1]:
        coordinates = coordinates + [coordinates[0]]

    center_lat = sum(c[0] for c in coordinates) / len(coordinates)
    center_lon = sum(c[1] for c in coordinates) / len(coordinates)

    m = folium.Map(
        location=[center_lat, center_lon],
        tiles=provider["tiles"],
        attr=provider["attr"],
        zoom_control=False,
        control_scale=False,
        attributionControl=False,
    )

    folium.Polygon(
        locations=coordinates,
        color='#00e5ff',
        fill=True,
        fill_color='#00e5ff',
        fill_opacity=0.10,
        weight=3,
        dash_array='10 6',
    ).add_to(m)

    for coord in coordinates:
        folium.CircleMarker(
            location=coord,
            radius=4,
            color='#ffffff',
            fill=True,
            fill_color='#00e5ff',
            fill_opacity=1.0,
            weight=2,
        ).add_to(m)

    m.fit_bounds([
        [min(c[0] for c in coordinates), min(c[1] for c in coordinates)],
        [max(c[0] for c in coordinates), max(c[1] for c in coordinates)],
    ])

    html_file = f'temp_map_{uuid.uuid4().hex}.html'
    m.save(html_file)

    driver = _acquire_driver()
    try:
        driver.get(f"file://{os.path.abspath(html_file)}")

        try:
            WebDriverWait(driver, 15).until(
                lambda d: d.execute_script(_TILES_LOADED_JS)
            )
            time.sleep(2)
        except Exception:
            logger.warning("Tile load wait timed out, proceeding with screenshot")

        driver.save_screenshot(output_filename)
        _release_driver(driver)
    except Exception:
        try:
            driver.quit()
        except Exception:
            pass
        raise
    finally:
        if os.path.exists(html_file):
            os.remove(html_file)

    logger.info("Map saved as %s", output_filename)
