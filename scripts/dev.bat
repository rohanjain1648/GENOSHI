@echo off
REM Development scripts for Windows users

if "%1"=="" goto help
if "%1"=="install" goto install
if "%1"=="test" goto test
if "%1"=="test-cov" goto test-cov
if "%1"=="format" goto format
if "%1"=="lint" goto lint
if "%1"=="fix" goto fix
if "%1"=="serve" goto serve
if "%1"=="pre-commit" goto pre-commit
if "%1"=="check-all" goto check-all
goto help

:help
echo.
echo 🛠️  Insurance Document Validation - Development Scripts (Windows)
echo.
echo Usage: scripts\dev.bat ^<command^>
echo.
echo Commands:
echo   install     Install development dependencies
echo   test        Run tests
echo   test-cov    Run tests with coverage
echo   format      Format code with black
echo   lint        Lint code with ruff
echo   fix         Fix linting issues
echo   serve       Run development server
echo   pre-commit  Install pre-commit hooks
echo   check-all   Run all quality checks
echo.
goto end

:install
echo 🔄 Installing dependencies...
pip install -e .[dev]
goto end

:test
echo 🔄 Running tests...
pytest
goto end

:test-cov
echo 🔄 Running tests with coverage...
pytest --cov=app --cov-report=term-missing --cov-report=html
goto end

:format
echo 🔄 Formatting code...
black .
goto end

:lint
echo 🔄 Linting code...
ruff check .
goto end

:fix
echo 🔄 Fixing linting issues...
ruff check . --fix
goto end

:serve
echo 🚀 Starting development server...
echo Server will be available at http://localhost:8000
echo API docs available at http://localhost:8000/docs
echo Press Ctrl+C to stop the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
goto end

:pre-commit
echo 🔄 Installing pre-commit hooks...
pre-commit install
goto end

:check-all
echo 🔍 Running all quality checks...
call black .
call ruff check .
call pytest --cov=app --cov-report=term-missing
echo ✅ All checks completed!
goto end

:end