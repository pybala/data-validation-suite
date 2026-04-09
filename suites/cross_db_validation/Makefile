# =============================================================================
# Makefile — Cross-DB Validation Framework
# =============================================================================
VENV    := .venv
PYTHON  := $(VENV)/bin/python
PIP     := $(VENV)/bin/pip

-include .env
export

CONFIG  ?= config/validation_config.yaml
OUTPUT  ?=
LOG_LEVEL ?= INFO

.PHONY: setup run lint clean help
.DEFAULT_GOAL := help

setup: ## Create venv and install dependencies
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	@if [ -f .env.example ] && [ ! -f .env ]; then cp .env.example .env; echo "Copied .env.example → .env"; fi
	@echo "Setup complete. Activate: source $(VENV)/bin/activate"

run: ## Run validation (CONFIG=path/to/config.yaml)
	@if [ -n "$(OUTPUT)" ]; then \
		$(PYTHON) main.py --config "$(CONFIG)" --output "$(OUTPUT)" --log-level $(LOG_LEVEL); \
	else \
		$(PYTHON) main.py --config "$(CONFIG)" --log-level $(LOG_LEVEL); \
	fi

lint: ## Run flake8 linter
	$(VENV)/bin/python -m flake8 --max-line-length=100 --exclude=$(VENV),__pycache__ \
		connectors/ core/ engine/ validators/ main.py

clean: ## Remove venv and cache files
	rm -rf $(VENV)
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "Clean complete."

help: ## Show this help
	@echo ""
	@echo "Cross-DB Validation Framework — Makefile targets"
	@echo "════════════════════════════════════════════════"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "Examples:"
	@echo "  make setup"
	@echo "  make run CONFIG=config/validation_config.yaml"
	@echo "  make run CONFIG=config/validation_config.yaml OUTPUT=results.json"
	@echo ""