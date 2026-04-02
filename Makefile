.PHONY: help backend-install backend-test backend-lint backend-package frontend-install frontend-build frontend-test infra-init infra-plan infra-apply

help:
	@echo "Personal Assistant - Available targets:"
	@echo ""
	@echo "  Backend:"
	@echo "    backend-install    Install Python dependencies"
	@echo "    backend-test       Run backend unit tests"
	@echo "    backend-lint       Run linting (ruff)"
	@echo "    backend-package    Package Lambda functions"
	@echo ""
	@echo "  Frontend:"
	@echo "    frontend-install   Install Node dependencies"
	@echo "    frontend-build     Build frontend for production"
	@echo "    frontend-test      Run frontend tests"
	@echo ""
	@echo "  Infrastructure:"
	@echo "    infra-init         Initialize Terraform"
	@echo "    infra-plan         Run Terraform plan"
	@echo "    infra-apply        Apply Terraform changes"

# Backend
backend-install:
	cd backend && pip install -e ".[dev]"

backend-test:
	cd backend && python -m pytest tests/ -v

backend-lint:
	cd backend && ruff check src/ tests/
	cd backend && ruff format --check src/ tests/

backend-package:
	cd backend && bash scripts/package_lambda.sh

# Frontend
frontend-install:
	cd frontend && npm install

frontend-build:
	cd frontend && npm run build

frontend-test:
	cd frontend && npm test

# Infrastructure
infra-init:
	cd infrastructure/environments/dev && terraform init

infra-plan:
	cd infrastructure/environments/dev && terraform plan

infra-apply:
	cd infrastructure/environments/dev && terraform apply
