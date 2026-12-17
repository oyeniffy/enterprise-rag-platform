.DEFAULT_GOAL := help
.PHONY: help install lint typecheck test check env up down logs token demo evidence
PYTHON ?= python

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /  /'

install: ## Install dependencies and the git hooks
	$(PYTHON) -m pip install -e ".[dev]"
	pre-commit install

lint: ## Lint and check formatting
	ruff check .
	ruff format --check .

typecheck: ## Strict type check
	mypy

test: ## Run all tests with coverage
	pytest --cov=rag_platform --cov-report=term-missing

check: lint typecheck test ## Everything CI runs

env: ## Create .env with a random development secret (once)
	@test -f .env || ($(PYTHON) -c "import secrets; print('RAG_SECRET_DEV_TOKEN_SECRET=' + secrets.token_urlsafe(48))" > .env && echo "created .env")

up: env ## Build and start the API in Docker
	docker compose up --build -d --wait
	@echo "API ready: http://localhost:8000/docs  (get a token with: make token)"

down: ## Stop and remove the containers
	docker compose down

logs: ## Follow the API logs
	docker compose logs -f api

token: env ## Print a development bearer token
	@$(PYTHON) scripts/dev_token.py

demo: ## Run the end-to-end demo against a running API (make up first)
	@bash scripts/demo.sh

evidence: ## Run the demo and save a transcript to docs/evidence/
	@bash scripts/demo.sh --save
