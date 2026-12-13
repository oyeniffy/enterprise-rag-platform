# Quickstart: run the platform locally

The local profile needs no cloud account. It uses deterministic local adapters, so the API,
authentication and plumbing are real, while the model, embeddings and index are stand-ins.

## With Docker

```bash
make up        # creates .env with a random secret, builds the image, waits until healthy
make token     # prints a development bearer token
curl localhost:8000/healthz
curl localhost:8000/readyz
curl -H "Authorization: Bearer $(make -s token)" localhost:8000/v1/whoami
make down
```

No `make`? Create the secret yourself, then use Docker Compose directly:

```bash
cp .env.example .env     # then put a random value of 32+ characters after the =
docker compose up --build -d --wait
python scripts/dev_token.py
docker compose down
```

## Without Docker

```bash
python -m venv .venv && source .venv/bin/activate     # Windows Git Bash: .venv/Scripts/activate
pip install -e ".[dev]"
export RAG_SECRET_DEV_TOKEN_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn rag_platform.api.main:app --reload
```

Interactive API docs are at http://localhost:8000/docs in the `dev` environment. They are
switched off when `RAG_ENVIRONMENT=prod`.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `RAG_PROFILE` | `local` | Adapter set. Only `local` exists so far. |
| `RAG_ENVIRONMENT` | `dev` | `prod` hides the API docs. |
| `RAG_LOG_LEVEL` | `INFO` | Structured JSON logs on stdout. |
| `RAG_DATA_DIR` | `data` | Where the local blob store writes. |
| `RAG_SECRET_DEV_TOKEN_SECRET` | none | Required. 32+ characters. Never reuse or commit it. |

## Checks before you open a pull request

```bash
make check     # lint, strict types, and all tests, the same as CI
```
