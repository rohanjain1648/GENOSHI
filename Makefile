# Insurance Document Validation - Development Makefile

.PHONY: help install test test-cov format lint fix serve pre-commit check-pre check-all clean

# Default target
help:
	@echo "🛠️  Insurance Document Validation - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install     Install development dependencies"
	@echo "  make pre-commit  Install pre-commit hooks"
	@echo ""
	@echo "Development:"
	@echo "  make serve       Run development server"
	@echo "  make test        Run tests"
	@echo "  make test-cov    Run tests with coverage"
	@echo ""
	@echo "Code Quality:"
	@echo "  make format      Format code with black"
	@echo "  make lint        Lint code with ruff"
	@echo "  make fix         Fix linting issues"
	@echo "  make check-pre   Run pre-commit on all files"
	@echo "  make check-all   Run all quality checks"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean       Clean up generated files"

# Setup commands
install:
	@python -m pip install -e .[dev]

pre-commit:
	@pre-commit install

# Development commands
serve:
	@echo "🚀 Starting development server..."
	@echo "Server will be available at http://localhost:8000"
	@echo "API docs available at http://localhost:8000/docs"
	@uvicorn main:app --reload --host 0.0.0.0 --port 8000

test:
	@pytest

test-cov:
	@pytest --cov=app --cov-report=term-missing --cov-report=html

# Code quality commands
format:
	@black .

lint:
	@ruff check .

fix:
	@ruff check . --fix

check-pre:
	@pre-commit run --all-files

check-all: format lint test-cov
	@echo "✅ All checks completed!"

# Cleanup
clean:
	@echo "🧹 Cleaning up generated files..."
	@rm -rf .pytest_cache/
	@rm -rf htmlcov/
	@rm -rf .coverage
	@rm -rf __pycache__/
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete
	@echo "✅ Cleanup completed!"

# Quick development setup
setup: install pre-commit
	@echo "🎉 Development environment setup complete!"
	@echo "Run 'make serve' to start the development server"