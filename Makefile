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
