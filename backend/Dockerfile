# Backend API image: FastAPI on uvicorn. Migrations run at start, so a deploy is just "pull + up".
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir uv==0.9.*

WORKDIR /app
# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app

RUN useradd --system --uid 10001 api
USER api

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"

# Migrations run on start unless RUN_MIGRATIONS=0: with several replicas, only one of them migrates.
CMD ["sh", "-c", "if [ \"${RUN_MIGRATIONS:-1}\" != 0 ]; then alembic upgrade head; fi && exec uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000 --workers 2"]
