"""ASGI entry point: `uvicorn rag_platform.api.main:app`."""

from rag_platform.api.app import create_app

app = create_app()
