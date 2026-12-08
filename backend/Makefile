SHELL := /bin/zsh
COMPOSE_ENV := $(shell test -f ../.env && echo "--env-file ../.env")
COMPOSE_MONITORING := docker compose $(COMPOSE_ENV) -f docker-compose.yml -f docker-compose.monitoring.yml

.PHONY: up down logs backend-logs db-up db-down db-logs db-reset migrate migrate-status test test-integration monitoring-up monitoring-down monitoring-logs demo-traffic

up:
	docker compose $(COMPOSE_ENV) up -d --build backend
	@echo "API logs: make backend-logs   (or: cd backend && docker compose logs -f backend)"

down:
	docker compose $(COMPOSE_ENV) down

logs:
	docker compose $(COMPOSE_ENV) logs -f backend db

backend-logs:
	docker compose $(COMPOSE_ENV) logs -f backend

db-up:
	docker compose $(COMPOSE_ENV) up -d db

db-down:
	docker compose $(COMPOSE_ENV) down

db-logs:
	docker compose $(COMPOSE_ENV) logs -f db

db-reset:
	docker compose $(COMPOSE_ENV) down -v
	docker compose $(COMPOSE_ENV) up -d db

migrate:
	python3 scripts/migrate.py up

migrate-status:
	python3 scripts/migrate.py status

test:
	python3 -m pytest test_app.py test_monitoring.py

test-integration:
	RUN_BACKEND_INTEGRATION=1 python3 -m pytest test_integration.py

monitoring-up:
	$(COMPOSE_MONITORING) up -d --build
	@echo "Grafana: http://127.0.0.1:$${GRAFANA_PORT:-3000}  (admin / see GRAFANA_ADMIN_PASSWORD)"
	@echo "Demo traffic: make demo-traffic"

monitoring-down:
	$(COMPOSE_MONITORING) down

monitoring-logs:
	$(COMPOSE_MONITORING) logs -f backend influxdb grafana

demo-traffic:
	python3 scripts/generate_demo_traffic.py --base-url http://127.0.0.1:5050 --rounds 15
