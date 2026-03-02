# MedFlow — Development Commands
# Usage: make <target>

.PHONY: help install dev dev-backend dev-frontend docker docker-down lint test clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Installation ───────────────────────────────────────────

install: ## Install all dependencies (backend + frontend)
	cd backend && pip install -r requirements.txt
	cd frontend && npm install

install-backend: ## Install backend dependencies only
	cd backend && pip install -r requirements.txt

install-frontend: ## Install frontend dependencies only
	cd frontend && npm install

# ─── Development ────────────────────────────────────────────

dev: ## Start both backend and frontend in dev mode
	@echo "Starting MedFlow development servers..."
	@echo "Backend: http://localhost:8000"
	@echo "Frontend: http://localhost:3000"
	@echo "API Docs: http://localhost:8000/docs"
	$(MAKE) dev-backend &
	$(MAKE) dev-frontend

dev-backend: ## Start backend only (FastAPI + Uvicorn hot reload)
	cd backend && uvicorn main:app --host 0.0.0.0 --port 8000 --reload

dev-frontend: ## Start frontend only (Next.js dev server)
	cd frontend && npm run dev

# ─── Docker ─────────────────────────────────────────────────

docker: ## Build and start with Docker Compose
	docker-compose up --build

docker-down: ## Stop Docker containers
	docker-compose down

docker-build: ## Build Docker images without starting
	docker-compose build

# ─── Code Quality ───────────────────────────────────────────

lint: ## Run linting
	cd backend && python -m py_compile main.py
	cd backend && python -m py_compile config.py
	cd frontend && npx next lint

# ─── Setup ──────────────────────────────────────────────────

setup-env: ## Create .env from example
	@if not exist backend\.env copy backend\.env.example backend\.env && echo "Created backend/.env — please fill in your API keys"

# ─── Cleanup ────────────────────────────────────────────────

clean: ## Clean build artifacts
	cd frontend && rmdir /s /q .next 2>nul || true
	cd frontend && rmdir /s /q node_modules 2>nul || true
	cd backend && del /q *.pyc 2>nul || true
	cd backend && rmdir /s /q __pycache__ 2>nul || true
