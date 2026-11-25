# The API's container image. Build from the repository root, not this folder: the one-time data
# load (app.mock_data.seed) runs normalized-data-model/ and reads data/, both found next to
# server_application/.
#
#   docker build -f server_application/Dockerfile -t pdp-kit-api .
#
# Serve (default command):
#   docker run -p 8000:8000 -e DATABASE_URL=... -e CORS_ORIGINS='["https://..."]' pdp-kit-api
# Migrate, then load the mock data into an empty database (a one-off task, before serving):
#   docker run -e DATABASE_URL=... pdp-kit-api \
#     sh -c "alembic upgrade head && python -m app.mock_data.seed --if-empty"
#
# APP_ENV defaults to production, which reads .env.production; real environment variables
# override it. DATABASE_URL is required and comes from the platform, never from the image.

FROM python:3.14.10-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

RUN useradd --create-home --uid 10001 app

WORKDIR /app/server_application

# Dependencies first, so code changes don't reinstall them. The virtualenv stays root-owned:
# the app only reads it.
COPY server_application/pyproject.toml server_application/uv.lock server_application/.python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

# The code is the app user's: the data load writes generated files (server_application/data/)
# and the pipeline's staging tables, logs and table files (normalized-data-model/).
COPY --chown=app:app server_application/ ./
COPY --chown=app:app normalized-data-model/ /app/normalized-data-model/
COPY --chown=app:app data/ /app/data/
RUN install -d -o app -g app /app/server_application/data
USER app

ENV PATH="/app/server_application/.venv/bin:$PATH" \
    APP_ENV=production

EXPOSE 8000

CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8000"]
