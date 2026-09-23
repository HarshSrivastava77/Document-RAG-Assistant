.PHONY: install test lint format typecheck up down logs ingest

PYTHON ?= python

install:
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check app tests scripts ui
	$(PYTHON) -m black --check --line-length 100 app tests scripts ui

format:
	$(PYTHON) -m ruff check --fix app tests scripts ui
	$(PYTHON) -m black --line-length 100 app tests scripts ui

typecheck:
	$(PYTHON) -m mypy app --ignore-missing-imports

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

ingest:
	$(PYTHON) -m scripts.ingest_documents data