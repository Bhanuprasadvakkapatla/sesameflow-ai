.PHONY: bootstrap seed migrate run test eval eval-ai reset-demo build
bootstrap:
	python -m pip install -r requirements.txt
seed:
	python -m scripts.generate_data
migrate:
	set -a; if [ -f .env ]; then . ./.env; fi; set +a; python -c "import app.main"
run:
	set -a; if [ -f .env ]; then . ./.env; fi; set +a; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
test:
	python -m unittest discover -s tests -v
eval:
	python -m scripts.benchmark
eval-ai:
	MODEL_EVAL_LOCAL=1 python -m scripts.benchmark
reset-demo:
	python -m scripts.reset_demo
build:
	docker compose build

.PHONY: verify-ollama test-browser
verify-ollama:
	python -m scripts.verify_ollama
test-browser:
	python tests/ui_smoke.py

.PHONY: quality eval-api
quality:
	python -m ruff check --select F,E9 app scripts tests
	python -m mypy --check-untyped-defs app
	python -m coverage run --source=app -m unittest discover -s tests -v
	python -m coverage report --precision=2 --fail-under=80
	python -m scripts.coverage_gate
	python -m scripts.benchmark --smoke
eval-api:
	python -m scripts.benchmark_api
