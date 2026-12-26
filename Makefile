# FitSphere AI-Service — common developer commands (run from repo root)

.PHONY: install dev test lint bench docker clean

install:
	cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -e ".[dev,cpu]"

dev:
	cd backend && uvicorn app.main:app --reload --port 8000

test:
	cd backend && pytest -q -m "not slow and not gpu"

lint:
	cd backend && ruff check app tests

bench:
	cd backend && python scripts/benchmark.py --url http://localhost:8000 --n 20

docker:
	docker compose up --build

clean:
	cd backend && rm -rf .pytest_cache .ruff_cache build dist *.egg-info
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
