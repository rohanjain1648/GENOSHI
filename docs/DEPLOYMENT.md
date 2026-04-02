# Deployment Guide

This guide covers various deployment options for the Insurance Document Validation System.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Environment Configuration](#environment-configuration)
- [Local Development](#local-development)
- [Docker Deployment](#docker-deployment)
- [Production Deployment](#production-deployment)
- [Cloud Deployment](#cloud-deployment)
- [Monitoring and Logging](#monitoring-and-logging)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

- **CPU**: 1+ cores (2+ recommended for production)
- **Memory**: 512MB minimum (1GB+ recommended for production)
- **Storage**: 1GB minimum
- **Network**: Internet access for Gemini API calls

### Software Requirements

- **Python**: 3.9 or higher
- **Docker**: 20.10+ (for containerized deployment)
- **Docker Compose**: 2.0+ (for multi-service deployment)

### API Keys

- **Google Gemini API Key**: Required for AI extraction functionality
  - Get one at: https://makersuite.google.com/app/apikey

## Environment Configuration

### Environment Variables

Create a `.env` file with the following variables:

```bash
# Required
GEMINI_API_KEY=your_gemini_api_key_here

# Optional - Application Settings
LOG_LEVEL=INFO                    # DEBUG, INFO, WARNING, ERROR
MAX_RETRIES=3                     # AI API retry attempts
VESSEL_REGISTRY_PATH=./valid_vessels.json

# Optional - Server Settings
HOST=0.0.0.0                      # Server host
PORT=8000                         # Server port
WORKERS=1                         # Number of worker processes

# Optional - Performance Settings
TIMEOUT=60                        # Request timeout in seconds
KEEPALIVE=2                       # Keep-alive timeout
MAX_REQUESTS=1000                 # Max requests per worker
MAX_REQUESTS_JITTER=50            # Jitter for max requests
```

### Production Environment Variables

For production deployments, consider these additional settings:

```bash
# Production Settings
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=WARNING

# Security
ALLOWED_HOSTS=your-domain.com,api.your-domain.com
CORS_ORIGINS=https://your-frontend.com

# Performance
WORKERS=4                         # Scale based on CPU cores
WORKER_CLASS=uvicorn.workers.UvicornWorker
WORKER_CONNECTIONS=1000
MAX_REQUESTS=10000
PRELOAD_APP=true

# Monitoring
SENTRY_DSN=your_sentry_dsn_here   # Error tracking
PROMETHEUS_PORT=9090              # Metrics endpoint
```

## Local Development

### Option 1: Direct Python Execution

```bash
# Install dependencies
pip install -e ".[dev]"

# Set up environment
cp .env.example .env
# Edit .env with your configuration

# Run the application
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Option 2: Using Make

```bash
# Setup
make install
make pre-commit

# Run
make serve
```

### Option 3: Using Development Scripts

```bash
# Linux/Mac
python scripts/dev.py serve

# Windows
scripts\dev.bat serve
```

## Docker Deployment

### Single Container Deployment

#### Development Mode

```bash
# Build development image
docker build --target development -t insurance-validation:dev .

# Run development container
docker run -d \
  --name insurance-validation-dev \
  -p 8000:8000 \
  -e GEMINI_API_KEY=your_api_key \
  -v $(pwd):/app \
  insurance-validation:dev
```

#### Production Mode

```bash
# Build production image
docker build --target production -t insurance-validation:prod .

# Run production container
docker run -d \
  --name insurance-validation-prod \
  -p 8000:8000 \
  -e GEMINI_API_KEY=your_api_key \
  --restart unless-stopped \
  insurance-validation:prod
```

### Docker Compose Deployment

#### Development Environment

```bash
# Start development environment
docker-compose up -d

# View logs
docker-compose logs -f app

# Stop environment
docker-compose down
```

#### Production Environment

```bash
# Start production environment
docker-compose --profile production up -d app-prod

# Start with all services (nginx, redis)
docker-compose --profile production --profile cache --profile proxy up -d

# View logs
docker-compose logs -f

# Stop all services
docker-compose down
```

### Docker Management Scripts

Use the provided Docker management scripts:

```bash
# Build images
python scripts/docker.py build-all

# Start development
python scripts/docker.py up-dev

# Start production
python scripts/docker.py up-prod

# View logs
python scripts/docker.py logs-app

# Clean up
python scripts/docker.py clean
```

## Production Deployment

### Production Checklist

Before deploying to production:

- [ ] Set `ENVIRONMENT=production` in environment variables
- [ ] Use strong, unique API keys
- [ ] Configure proper logging levels
- [ ] Set up monitoring and alerting
- [ ] Configure reverse proxy (nginx)
- [ ] Set up SSL/TLS certificates
- [ ] Configure firewall rules
- [ ] Set up backup procedures
- [ ] Test disaster recovery procedures

### Reverse Proxy Configuration

#### Nginx Configuration

The project includes a production-ready nginx configuration in `docker/nginx.conf`. Key features:

- Rate limiting
- Security headers
- Gzip compression
- Health check bypass
- SSL/TLS support (commented out)

To use with SSL:

1. Obtain SSL certificates
2. Uncomment and configure the HTTPS server block
3. Update certificate paths

#### Example nginx setup:

```bash
# Copy nginx configuration
sudo cp docker/nginx.conf /etc/nginx/sites-available/insurance-validation
sudo ln -s /etc/nginx/sites-available/insurance-validation /etc/nginx/sites-enabled/

# Test configuration
sudo nginx -t

# Reload nginx
sudo systemctl reload nginx
```

### Process Management

#### Using systemd

Create a systemd service file:

```bash
sudo nano /etc/systemd/system/insurance-validation.service
```

```ini
[Unit]
Description=Insurance Document Validation API
After=network.target

[Service]
Type=exec
User=www-data
Group=www-data
WorkingDirectory=/opt/insurance-validation
Environment=PATH=/opt/insurance-validation/venv/bin
EnvironmentFile=/opt/insurance-validation/.env
ExecStart=/opt/insurance-validation/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
ExecReload=/bin/kill -HUP $MAINPID
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable insurance-validation
sudo systemctl start insurance-validation
sudo systemctl status insurance-validation
```

#### Using Docker Compose in Production

For production Docker deployment:

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  app:
    image: insurance-validation:prod
    restart: unless-stopped
    environment:
      - GEMINI_API_KEY=${GEMINI_API_KEY}
      - WORKERS=4
      - LOG_LEVEL=WARNING
    ports:
      - "8000:8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    deploy:
      resources:
        limits:
          memory: 1G
          cpus: '1.0'
        reservations:
          memory: 512M
          cpus: '0.5'
```

## Cloud Deployment

### AWS Deployment

#### Using AWS ECS

1. **Build and push Docker image:**

```bash
# Build image
docker build --target production -t insurance-validation:prod .

# Tag for ECR
docker tag insurance-validation:prod 123456789012.dkr.ecr.us-east-1.amazonaws.com/insurance-validation:latest

# Push to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin 123456789012.dkr.ecr.us-east-1.amazonaws.com
docker push 123456789012.dkr.ecr.us-east-1.amazonaws.com/insurance-validation:latest
```

2. **Create ECS task definition:**

```json
{
  "family": "insurance-validation",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::123456789012:role/ecsTaskExecutionRole",
  "containerDefinitions": [
    {
      "name": "insurance-validation",
      "image": "123456789012.dkr.ecr.us-east-1.amazonaws.com/insurance-validation:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "GEMINI_API_KEY",
          "value": "your_api_key"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/insurance-validation",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

#### Using AWS Lambda

For serverless deployment, you can adapt the application for Lambda:

```python
# lambda_handler.py
from mangum import Mangum
from main import app

handler = Mangum(app)
```

### Google Cloud Platform

#### Using Cloud Run

```bash
# Build and deploy
gcloud builds submit --tag gcr.io/PROJECT_ID/insurance-validation
gcloud run deploy --image gcr.io/PROJECT_ID/insurance-validation --platform managed
```

### Azure Deployment

#### Using Azure Container Instances

```bash
# Create resource group
az group create --name insurance-validation-rg --location eastus

# Deploy container
az container create \
  --resource-group insurance-validation-rg \
  --name insurance-validation \
  --image insurance-validation:prod \
  --dns-name-label insurance-validation \
  --ports 8000 \
  --environment-variables GEMINI_API_KEY=your_api_key
```

## Monitoring and Logging

### Health Checks

The application provides a health check endpoint:

```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### Logging Configuration

Configure logging levels via environment variables:

```bash
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR, CRITICAL
```

### Application Metrics

Consider integrating with monitoring solutions:

- **Prometheus**: For metrics collection
- **Grafana**: For metrics visualization
- **Sentry**: For error tracking
- **DataDog**: For comprehensive monitoring

### Log Aggregation

For production deployments, consider:

- **ELK Stack** (Elasticsearch, Logstash, Kibana)
- **Fluentd** for log forwarding
- **CloudWatch Logs** (AWS)
- **Google Cloud Logging** (GCP)
- **Azure Monitor** (Azure)

## Troubleshooting

### Common Deployment Issues

#### 1. Container Won't Start

**Symptoms:**
- Container exits immediately
- Health checks fail

**Solutions:**
```bash
# Check container logs
docker logs container_name

# Check environment variables
docker exec container_name env

# Verify API key
docker exec container_name curl -f http://localhost:8000/health
```

#### 2. API Key Issues

**Symptoms:**
- 401 Unauthorized errors
- AI extraction failures

**Solutions:**
- Verify API key is correct
- Check API key permissions
- Verify environment variable is set

#### 3. Performance Issues

**Symptoms:**
- Slow response times
- High memory usage
- Timeout errors

**Solutions:**
```bash
# Monitor resource usage
docker stats

# Increase worker count
WORKERS=4

# Adjust memory limits
docker run -m 2g insurance-validation:prod
```

#### 4. Network Issues

**Symptoms:**
- Cannot reach external APIs
- Connection timeouts

**Solutions:**
- Check firewall rules
- Verify DNS resolution
- Test network connectivity

### Debugging Commands

```bash
# Check application logs
docker-compose logs -f app

# Access container shell
docker-compose exec app /bin/bash

# Test API endpoints
curl -X POST http://localhost:8000/validate \
  -H "Content-Type: application/json" \
  -d '{"document_text": "test"}'

# Check resource usage
docker stats

# Verify environment
docker-compose exec app env | grep GEMINI
```

### Performance Tuning

#### Application Level

```bash
# Increase workers
WORKERS=4

# Adjust timeouts
TIMEOUT=120

# Enable keep-alive
KEEPALIVE=5
```

#### Container Level

```bash
# Increase memory limit
docker run -m 2g insurance-validation:prod

# Set CPU limits
docker run --cpus="1.5" insurance-validation:prod
```

#### System Level

```bash
# Increase file descriptors
ulimit -n 65536

# Adjust kernel parameters
echo 'net.core.somaxconn = 65536' >> /etc/sysctl.conf
sysctl -p
```

## Security Considerations

### API Security

- Use HTTPS in production
- Implement rate limiting
- Validate all inputs
- Sanitize error messages

### Container Security

- Use non-root user
- Scan images for vulnerabilities
- Keep base images updated
- Use minimal base images

### Network Security

- Configure firewalls
- Use private networks
- Implement VPN access
- Monitor network traffic

### Data Security

- Encrypt data in transit
- Secure API keys
- Implement audit logging
- Regular security updates

## Backup and Recovery

### Data Backup

The application is stateless, but consider backing up:

- Configuration files
- Environment variables
- Vessel registry data
- Application logs

### Disaster Recovery

1. **Document procedures**
2. **Test recovery processes**
3. **Maintain infrastructure as code**
4. **Monitor backup integrity**
5. **Plan for different failure scenarios**

## Scaling

### Horizontal Scaling

```bash
# Scale with Docker Compose
docker-compose up -d --scale app=3

# Scale with Kubernetes
kubectl scale deployment insurance-validation --replicas=5
```

### Vertical Scaling

```bash
# Increase container resources
docker run -m 4g --cpus="2.0" insurance-validation:prod

# Increase worker count
WORKERS=8
```

### Load Balancing

Use a load balancer to distribute traffic:

- **nginx** (included in docker-compose)
- **HAProxy**
- **AWS Application Load Balancer**
- **Google Cloud Load Balancer**
- **Azure Load Balancer**

This deployment guide should help you successfully deploy the Insurance Document Validation System in various environments. For specific deployment scenarios not covered here, consult the relevant cloud provider documentation or container orchestration platform guides.