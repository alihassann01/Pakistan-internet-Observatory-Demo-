"""Single-origin deployment of the React dashboard and its API."""
from pathlib import Path
import os

from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

os.environ.setdefault("DATABASE_URL", "sqlite:///./pio-hosted.db")
os.environ["PIO_HOSTED_DEMO"] = "1"

from main import app

WEB_ROOT = Path(os.environ.get(
    "PIO_WEB_ROOT",
    str(Path(__file__).resolve().parents[1] / "frontend" / "dist"),
))

if not (WEB_ROOT / "index.html").is_file():
    raise RuntimeError("Build the frontend before starting the hosted dashboard.")

app.mount("/assets", StaticFiles(directory=WEB_ROOT / "assets"), name="dashboard-assets")


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get("/pakistan_provinces.geojson", include_in_schema=False)
def province_boundaries():
    return FileResponse(WEB_ROOT / "pakistan_provinces.geojson", media_type="application/geo+json")


@app.get("/", include_in_schema=False)
@app.get("/{path:path}", include_in_schema=False)
def dashboard(path: str = ""):
    if path and path not in {"compare", "evaluation", "ioda", "quick-test"} and not path.startswith("incident/"):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(WEB_ROOT / "index.html", headers={"Cache-Control": "no-cache"})
