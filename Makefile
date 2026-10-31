SHELL := /bin/bash
COMPOSE := ./scripts/compose.sh

.PHONY: help validate preflight install uninstall repair-docker up down restart build ps status logs test smoke platform-test demo-data seed backup restore update diagnose lint format clean ai-install

help:
	@echo "Tawjeeh CRM — production workspace"
	@echo "  make validate     Validate source integrity and consistency"
	@echo "  make preflight    Validate the Ubuntu host"
	@echo "  make install      Install and start the complete stack"
	@echo "  make uninstall    Interactively remove Tawjeeh containers, data and images"
	@echo "  make repair-docker Recover and verify the local Docker daemon"
	@echo "  make ai-install   Install the configured local AI model"
	@echo "  make up           Start services"
	@echo "  make down         Stop services"
	@echo "  make logs         Follow application logs"
	@echo "  make test         Run backend and frontend tests"
	@echo "  make smoke        Run end-to-end smoke tests"
	@echo "  make platform-test Run complete QA and 132+ live platform assertions"
	@echo "  make demo-data    Load or refresh the persistent guided-demo dataset"
	@echo "  make status       Show service and endpoint health"
	@echo "  make backup       Backup PostgreSQL and uploads"
	@echo "  make update       Backup, update, migrate and validate"
	@echo "  make diagnose     Export a diagnostic report"

validate:
	./scripts/validate-source.sh

preflight:
	./scripts/preflight.sh

install:
	./scripts/install.sh

uninstall:
	./scripts/uninstall.sh

repair-docker:
	./scripts/repair-docker.sh

ai-install:
	./scripts/install-lmstudio.sh

up:
	$(COMPOSE) up -d --build

build:
	$(COMPOSE) build --pull

down:
	$(COMPOSE) down

restart:
	$(COMPOSE) restart

ps:
	$(COMPOSE) ps

status:
	./scripts/status.sh

logs:
	./scripts/logs.sh

test:
	./scripts/test.sh

smoke:
	./scripts/smoke-test.sh

platform-test:
	./scripts/platform-test.sh

demo-data:
	./scripts/demo-data.sh

seed:
	$(COMPOSE) run --rm backend python -m app.seed

backup:
	./scripts/backup.sh

update:
	./scripts/update.sh

diagnose:
	./scripts/diagnose.sh

restore:
	@test -n "$(BACKUP_DIR)" || { echo "Usage: make restore BACKUP_DIR=/absolute/path/to/backup" >&2; exit 2; }
	./scripts/restore.sh "$(BACKUP_DIR)"

lint:
	./scripts/test.sh --lint-only

format:
	$(COMPOSE) run --rm --no-deps backend-test ruff format app tests

clean:
	$(COMPOSE) down -v --remove-orphans
