"""Serve the built React app (dist/) from the same FastAPI process as the API.

One process, one URL:

    /api/*    the JSON API, unchanged
    /         dist/index.html
    /assets/  the hashed JS and CSS from the Vite build
    anything else that is not a file in dist/  ->  dist/index.html, so a
              client-side route survives a reload or a pasted link

`mount_front_end(app)` is called from app/serve.py, which is the entry point
`start.sh` and the container use. `uvicorn app.main:app` is untouched and still
serves the API alone, so the local two-terminal flow does not change, and with
no dist/ build present nothing here does anything either.
"""
import os
from pathlib import Path

from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from .config import BANNER, SERVICE_NAME, VERSION

# Same default the Vite build writes to: <repo>/dist, overridable for a host
# that unpacks the build somewhere else.
DIST_DIR = Path(os.environ.get("CPW_DIST", str(Path(__file__).resolve().parent.parent / "dist")))


def _insert_before_root(app, route):
    """Put a page route just ahead of the JSON "/" route app/main.py defines."""
    routes = app.router.routes
    for position, existing in enumerate(routes):
        if getattr(existing, "path", None) == "/" and "GET" in (getattr(existing, "methods", None) or ()):
            routes.insert(position, route)
            return
    routes.append(route)


def _info_route():
    """What this service is, at /api/info, whether or not a build is present."""

    async def info(request):
        return JSONResponse({"service": SERVICE_NAME, "version": VERSION, "docs": "/docs",
                             "health": "/api/health", "banner": BANNER,
                             "front_end": (DIST_DIR / "index.html").is_file()})

    return Route("/api/info", info, methods=["GET", "HEAD"])


def _page_route(index):
    """One route for every non-API path: a real file, else the app shell."""

    async def page(request):
        path = request.path_params.get("path", "")
        # An unclaimed /api/... stays a JSON 404, never a page: a mistyped
        # endpoint must not come back as index.html with a 200.
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if path:
            candidate = (DIST_DIR / path).resolve()
            # Never serve outside dist/, whatever the path says.
            if DIST_DIR.resolve() in candidate.parents and candidate.is_file():
                return FileResponse(candidate)
        # No caching on the shell, so a redeploy takes effect on the next load.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return Route("/{path:path}", page, methods=["GET", "HEAD"])


def mount_front_end(app) -> bool:
    """Serve dist/ at / if it exists. Returns whether a build was found."""
    # app/main.py answers "/" with a small JSON summary. When there is a build
    # the app takes that path over, and /api/info keeps the summary reachable.
    _insert_before_root(app, _info_route())

    index = DIST_DIR / "index.html"
    if not index.is_file():
        return False

    assets = DIST_DIR / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    _insert_before_root(app, _page_route(index))
    return True
