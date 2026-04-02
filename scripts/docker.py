#!/usr/bin/env python3
"""
Docker management scripts for the insurance document validation service.
"""
import subprocess
import sys
import os

def run_command(cmd, description):
    """Run a command and handle errors."""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True)
        print(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed with exit code {e.returncode}")
        return False

def build_dev():
    """Build development Docker image."""
    return run_command(
        "docker build --target development -t insurance-validation:dev .",
        "Building development Docker image"
    )

def build_prod():
    """Build production Docker image."""
    return run_command(
        "docker build --target production -t insurance-validation:prod .",
        "Building production Docker image"
    )

def build_all():
    """Build all Docker images."""
    return build_dev() and build_prod()

def up_dev():
    """Start development environment."""
    return run_command(
        "docker-compose up -d app",
        "Starting development environment"
    )

def up_prod():
    """Start production environment."""
    return run_command(
        "docker-compose --profile production up -d app-prod",
        "Starting production environment"
    )

def up_full():
    """Start full environment with all services."""
    return run_command(
        "docker-compose --profile production --profile cache --profile proxy up -d",
        "Starting full environment"
    )

def down():
    """Stop all services."""
    return run_command(
        "docker-compose down",
        "Stopping all services"
    )

def logs():
    """Show logs from all services."""
    return run_command(
        "docker-compose logs -f",
        "Showing logs"
    )

def logs_app():
    """Show logs from app service only."""
    return run_command(
        "docker-compose logs -f app",
        "Showing app logs"
    )

def shell():
    """Open shell in running app container."""
    return run_command(
        "docker-compose exec app /bin/bash",
        "Opening shell in app container"
    )

def test():
    """Run tests in Docker container."""
    return run_command(
        "docker-compose exec app pytest",
        "Running tests in container"
    )

def clean():
    """Clean up Docker resources."""
    commands = [
        ("docker-compose down -v", "Stopping services and removing volumes"),
        ("docker system prune -f", "Cleaning up unused Docker resources"),
        ("docker image prune -f", "Cleaning up unused images"),
    ]
    
    success = True
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            success = False
    
    return success

def health_check():
    """Check health of running services."""
    return run_command(
        "docker-compose ps",
        "Checking service health"
    )

def main():
    """Main CLI interface."""
    if len(sys.argv) < 2:
        print("""
🐳 Insurance Document Validation - Docker Management

Usage: python scripts/docker.py <command>

Build Commands:
  build-dev   Build development Docker image
  build-prod  Build production Docker image
  build-all   Build all Docker images

Run Commands:
  up-dev      Start development environment
  up-prod     Start production environment
  up-full     Start full environment (with nginx, redis)
  down        Stop all services

Management Commands:
  logs        Show logs from all services
  logs-app    Show logs from app service only
  shell       Open shell in running app container
  test        Run tests in Docker container
  health      Check health of running services
  clean       Clean up Docker resources

Examples:
  python scripts/docker.py build-all
  python scripts/docker.py up-dev
  python scripts/docker.py logs-app
        """)
        return

    command = sys.argv[1]
    
    commands = {
        "build-dev": build_dev,
        "build-prod": build_prod,
        "build-all": build_all,
        "up-dev": up_dev,
        "up-prod": up_prod,
        "up-full": up_full,
        "down": down,
        "logs": logs,
        "logs-app": logs_app,
        "shell": shell,
        "test": test,
        "health": health_check,
        "clean": clean,
    }
    
    if command in commands:
        success = commands[command]()
        sys.exit(0 if success else 1)
    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()