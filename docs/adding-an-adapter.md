# Adding an adapter

Core code depends on **ports** (`src/rag_platform/ports/`), never on a specific provider.
An adapter implements one port for one provider (for example Azure AI Search for `VectorIndex`).

1. Pick the port you are implementing and read its docstrings. The contract is part of the port.
2. Implement it under `src/rag_platform/adapters/<provider>/`.
3. Register a factory for it in `tests/contracts/conftest.py`: add a name to the `params` list of
   the matching fixture and return a callable that builds your adapter.
4. Run `pytest tests/contracts`. Every contract test for that port must pass **without editing
   the tests**. If a contract seems wrong, open an issue and discuss it first.
5. Run `pytest tests/architecture`. Adapters must not import `rag_platform.api` or
   `rag_platform.bootstrap`, and domain and ports must not import any SDK or adapter.

## Rules every adapter follows

- Map provider errors onto the `PortError` subclasses in `ports/errors.py`.
- Never put secret values, tokens or document content in an error message or log line.
- Enforce tenant and principal scoping inside the adapter, not only in the caller.
- Writes must be idempotent where the port says so.
