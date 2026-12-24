# syntax=docker/dockerfile:1
# One image, one port, one URL: Node builds the React bundle, Python serves it
# together with the FastAPI app. Nothing else is needed at runtime - no
# database server, no network call, no second service.

# ---- build the front end -------------------------------------------------
FROM node:20-slim AS frontend
WORKDIR /build
# npm ci needs the lock file, so the dependency install is reproducible and
# cached on package*.json alone.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.js ./
COPY src ./src
# No VITE_API_BASE: the build calls /api/... on its own origin.
RUN npm run build

# ---- run the app ---------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    CPW_DB=/data/workbench.db
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY data ./data
COPY seed.py start.sh ./
COPY --from=frontend /build/dist ./dist
RUN chmod +x start.sh && mkdir -p /data
EXPOSE 8000
CMD ["./start.sh"]
