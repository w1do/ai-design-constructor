FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /srv

COPY pyproject.toml uv.lock ./
COPY services/api/pyproject.toml services/api/pyproject.toml
COPY packages packages

RUN uv sync --frozen --no-dev --package uiforge-api --no-install-project

COPY services/api/app services/api/app
COPY services/api/migrations services/api/migrations
COPY services/api/alembic.ini services/api/alembic.ini

RUN uv sync --frozen --no-dev --package uiforge-api

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/srv/.venv/bin:$PATH"

RUN useradd --create-home --uid 10001 app

WORKDIR /srv/services/api

COPY --chown=app:app --from=builder /srv/.venv /srv/.venv
COPY --chown=app:app --from=builder /srv/pyproject.toml /srv/pyproject.toml
COPY --chown=app:app --from=builder /srv/uv.lock /srv/uv.lock
COPY --chown=app:app --from=builder /srv/services/api /srv/services/api

USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
