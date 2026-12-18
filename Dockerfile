# ResolveLoop API + agent (CPU). Built by Cloud Build (`make deploy`) or `docker build .`

# Stage 1: the reviewer console (static files served by the API at /console/)
FROM node:20-slim AS console
WORKDIR /console
COPY console/package.json console/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY console/ ./
RUN npm run build

# Stage 2: the API
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.14 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    FASTEMBED_CACHE_PATH=/app/.cache/fastembed PYTHONUNBUFFERED=1
WORKDIR /app

# Dependencies first (cached layer)
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

# Application code and the non-sensitive data it needs at runtime
COPY src ./src
COPY signal_miner ./signal_miner
COPY config ./config
COPY data/cfpb/product_map.yaml ./data/cfpb/product_map.yaml
COPY data/policies ./data/policies
COPY --from=console /console/dist ./console/dist
RUN uv sync --locked --no-dev

# Bake the embedding model into the image so cold starts don't download it
RUN uv run --no-sync python -c "from resolveloop.retrieval.embed import _model; _model()"

RUN useradd --create-home app && chown -R app /app
USER app
EXPOSE 8080
CMD ["sh", "-c", "uv run --no-sync uvicorn resolveloop.api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
