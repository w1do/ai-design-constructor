.PHONY: install sync fmt lint typecheck test check run migrate migrate-sqlite up down logs

install:
	uv sync

sync:
	uv sync --frozen

fmt:
	uv run ruff format .
	uv run ruff check . --fix

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy --strict services

test:
	uv run pytest -q

check: lint typecheck test

run:
	cd services/api && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

migrate:
	cd services/api && uv run alembic upgrade head

migrate-sqlite:
	UIFORGE_DATABASE__URL=sqlite+aiosqlite:///./uiforge.db uv run alembic -c services/api/alembic.ini upgrade head

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f api
