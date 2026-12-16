.PHONY: install test lint fmt smoke mine mine-counts db-up db-down

install:
	uv sync

test:
	uv run pytest -q

lint:
	uv run ruff check .

fmt:
	uv run ruff check . --fix
	uv run ruff format .

smoke:            ## one traced LLM call -> Arize AX
	uv run python -m resolveloop.smoke

mine:             ## refresh docs/evidence (pull + LLM extraction)
	uv run python -m signal_miner.cli all

mine-counts:      ## refresh counts + keyword tags only (no LLM)
	uv run python -m signal_miner.cli all --no-llm

db-up:
	docker compose up -d postgres

db-down:
	docker compose down
