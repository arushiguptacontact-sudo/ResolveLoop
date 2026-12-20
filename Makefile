.PHONY: install test lint fmt smoke mine mine-counts db-up db-down db-init seed ingest data serve deploy eval eval-smoke eval-dev eval-frontier eval-distilled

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

db-init:          ## create roles, database, schema (idempotent)
	uv run python -m resolveloop.db.bootstrap

seed:             ## synthetic customers/accounts/transactions for every local complaint
	uv run python -m resolveloop.db.seed

ingest:           ## chunk + embed the policy pack into pgvector
	uv run python -m resolveloop.db.ingest_policies

data:             ## download CFPB narratives archive and build datasets
	uv run python data/cfpb/download.py
	uv run python data/cfpb/sample.py build

serve:            ## run the API locally on :8000
	uv run uvicorn resolveloop.api.main:app --reload --port 8000

deploy:           ## build with Cloud Build and deploy to Cloud Run (runbook: docs/runbook.md)
	./deploy/cloudrun.sh build && ./deploy/cloudrun.sh deploy

eval:             ## score the agent on the golden CI split (needs a working OpenRouter key)
	uv run python -m resolveloop.evals.run --split ci --name ci-latest

eval-smoke:       ## 10 cases, no judges: quick wiring check
	uv run python -m resolveloop.evals.run --split dev --limit 10 --no-judges --max-cost-usd 0.5 --name smoke

eval-dev:         ## fixed 60-case dev slice, no judges: cheap iteration (~$0.70)
	uv run python -m resolveloop.evals.run --split dev --no-judges --name dev-latest

eval-frontier:    ## one-off all-Sonnet reference on the dev slice for Gate 4 (~$2)
	RESOLVELOOP_MODELS_CONFIG=config/models.frontier.yaml uv run python -m resolveloop.evals.run --split dev --name frontier-reference

eval-distilled:   ## Gate 4: distilled triage on vLLM (needs VLLM_BASE_URL, VLLM_API_KEY) (~$0.90 + GPU time)
	RESOLVELOOP_MODELS_CONFIG=config/models.distilled-colab.yaml uv run python -m resolveloop.evals.run --split dev --name distilled-dev
	RESOLVELOOP_MODELS_CONFIG=config/models.distilled-colab.yaml uv run python -m resolveloop.evals.scenarios --name scenarios-distilled
