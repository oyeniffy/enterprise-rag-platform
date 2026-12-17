# Enterprise RAG Platform with End-to-End Evaluation and Assurance Pipeline

[![CI](https://github.com/oyeniffy/enterprise-rag-platform-evaluation-assurance/actions/workflows/ci.yml/badge.svg)](https://github.com/oyeniffy/enterprise-rag-platform-evaluation-assurance/actions/workflows/ci.yml)
[![Container](https://github.com/oyeniffy/enterprise-rag-platform-evaluation-assurance/actions/workflows/container.yml/badge.svg)](https://github.com/oyeniffy/enterprise-rag-platform-evaluation-assurance/actions/workflows/container.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Enterprise RAG platform on Azure and Kubernetes with an end-to-end evaluation and assurance pipeline

## Development setup

Requires Python 3.11 or newer and Git.

```bash
git clone https://github.com/oyeniffy/enterprise-rag-platform-evaluation-assurance.git
cd enterprise-rag-platform-evaluation-assurance
python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -e ".[dev]"
pre-commit install
pytest
```

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

See [docs/quickstart.md](docs/quickstart.md) to run the platform locally.

To check that it works yourself, see [docs/verify.md](docs/verify.md).
