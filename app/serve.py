"""Entry point for the single-service deploy: the API and the built front end.

    uvicorn app.serve:app --host 0.0.0.0 --port 8000     # or ./start.sh

`app.main:app` is the API on its own and stays exactly as it is, so the local
two-terminal development flow (uvicorn on 8000, Vite on 5173) is unchanged.
This module only adds the static front end when `npm run build` has produced
dist/. Nothing else in the app is modified or replaced.
"""
from .frontend import mount_front_end
from .main import app

FRONT_END_SERVED = mount_front_end(app)

__all__ = ["app", "FRONT_END_SERVED"]
