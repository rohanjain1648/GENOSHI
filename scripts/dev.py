#!/usr/bin/env python3
"""
Development scripts for the insurance document validation service.
"""
import subprocess
import sys
import os
from pathlib import Path

def run_command(cmd, description):
    """Run a command and handle errors."""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed")
        if e.stdout:
            print("STDOUT:", e.stdout)
        if e.stderr:
            print("STDERR:", e.stderr)
        return False

def install_deps():
    """Install development dependencies."""
    return run_command("pip install -e .[dev]", "Installing dependencies")

def run_tests():
    """Run the test suite."""
    return run_command("pytest", "Running tests")

def run_tests_with_coverage():
    """Run tests with coverage report."""
    return run_command("pytest --cov=app --cov-report=term-missing --cov-report=html", "Running tests with coverage")

def format_code():
    """Format code with black."""
    return run_command("black .", "Formatting code with black")

def lint_code():
    """Lint code with ruff."""
    return run_command("ruff check .", "Linting code with ruff")

def fix_lint():
    """Fix linting issues with ruff."""
    return run_command("ruff check . --fix", "Fixing linting issues")

def run_server():
    """Run the development server."""
    print("🚀 Starting development server...")
    print("Server will be available at http://localhost:8000")
    print("API docs available at http://localhost:8000/docs")
    print("Press Ctrl+C to stop the server")
    os.system("uvicorn main:app --reload --host 0.0.0.0 --port 8000")

def setup_pre_commit():
    """Install pre-commit hooks."""
    return run_command("pre-commit install", "Installing pre-commit hooks")

def run_pre_commit():
    """Run pre-commit on all files."""
    return run_command("pre-commit run --all-files", "Running pre-commit checks")

def check_all():
    """Run all quality checks."""
    print("🔍 Running all quality checks...")
    checks = [
        ("Formatting", format_code),
        ("Linting", lint_code),
        ("Tests", run_tests_with_coverage),
    ]
    
    failed_checks = []
    for name, check_func in checks:
        if not check_func():
            failed_checks.append(name)
    
    if failed_checks:
        print(f"\n❌ Failed checks: {', '.join(failed_checks)}")
        return False
    else:
        print("\n✅ All checks passed!")
        return True

def main():
    """Main CLI interface."""
    if len(sys.argv) < 2:
        print("""
🛠️  Insurance Document Validation - Development Scripts

Usage: python scripts/dev.py <command>

Commands:
  install     Install development dependencies
  test        Run tests
  test-cov    Run tests with coverage
  format      Format code with black
  lint        Lint code with ruff
  fix         Fix linting issues
  serve       Run development server
  pre-commit  Install pre-commit hooks
  check-pre   Run pre-commit on all files
  check-all   Run all quality checks
  
Examples:
  python scripts/dev.py install
  python scripts/dev.py serve
  python scripts/dev.py check-all
        """)
        return

    command = sys.argv[1]
    
    commands = {
        "install": install_deps,
        "test": run_tests,
        "test-cov": run_tests_with_coverage,
        "format": format_code,
        "lint": lint_code,
        "fix": fix_lint,
        "serve": run_server,
        "pre-commit": setup_pre_commit,
        "check-pre": run_pre_commit,
        "check-all": check_all,
    }
    
    if command in commands:
        success = commands[command]()
        sys.exit(0 if success else 1)
    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()