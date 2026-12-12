# enterprise-rag-platform
Enterprise RAG platform on Azure and Kubernetes with an end-to-end evaluation and assurance pipeline

## Development setup

Requires Python 3.11 or newer and Git.

```bash
git clone https://github.com/oyeniffy/enterprise-rag-platform.git
cd enterprise-rag-platform
python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -e ".[dev]"
pre-commit install
pytest
```

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).
