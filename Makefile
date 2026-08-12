.PHONY: up down migrate test lint

up:
	docker compose up --build -d

down:
	docker compose down

migrate:
	docker compose run --rm migrations

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy accounts
