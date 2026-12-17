.PHONY: up down build test validate deploy scale demo

up:
	docker compose up -d --build

down:
	docker compose down -v

build:
	docker compose build

test:
	cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pytest -q
	cd frontend && npm ci && npm run build

validate:
	docker compose config
	docker compose config --quiet

deploy:
	bash scripts/deploy.sh

scale:
	bash scripts/scale.sh $REPLICAS

demo:
	docker compose ps
	curl -fsS http://localhost:8080/api/status
