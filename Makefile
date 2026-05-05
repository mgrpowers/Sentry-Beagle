.PHONY: dev backend frontend install test check-ollama

install:
	python3 -m pip install -U pip
	python3 -m pip install -e ".[dev]"
	cd frontend && npm install

venv:
	python3 -m venv .venv
	@echo "Activate: source .venv/bin/activate  then  make install"

check-ollama:
	@echo "Checking Ollama at 127.0.0.1:11434 ..."
	@curl -sf http://127.0.0.1:11434/api/tags >/dev/null && echo "Ollama OK" || (echo "Ollama not reachable; start it with: ollama serve" && exit 1)

backend:
	cd backend && PYTHONPATH=. uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

frontend:
	cd frontend && npm run dev

dev:
	@echo "Run in two terminals: make backend   and   make frontend"
	@echo "Optional: make check-ollama (verifies local Ollama)"

test:
	cd backend && PYTHONPATH=. pytest tests -q
