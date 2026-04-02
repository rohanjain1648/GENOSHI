# Insurance Document Validation System

> AI-powered microservice that extracts and validates structured data from unstructured marine insurance documents using Google Gemini and FastAPI.

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [What The Platform Does](#2-what-the-platform-does)
3. [System Overview](#3-system-overview)
4. [System Architecture](#4-system-architecture)
5. [Code Structure & Reproducibility](#5-code-structure--reproducibility)
6. [Core Logic Deep Dive](#6-core-logic-deep-dive)
7. [Architecture Decisions](#7-architecture-decisions)
8. [Performance Optimizations](#8-performance-optimizations)
9. [Setup Instructions](#9-setup-instructions)
10. [API Reference](#10-api-reference)
11. [Known Limitations](#11-known-limitations)
12. [What I'd Improve With More Time](#12-what-id-improve-with-more-time)

---

## 1. Problem Statement

Insurance companies receive thousands of policy documents daily in unstructured, free-text formats. These documents vary wildly in layout, terminology, and structure — making manual data extraction slow, error-prone, and expensive.

**The core challenges:**

- Policy documents have no standard format. The same field (e.g. policy start date) might appear as `"Effective Date"`, `"From"`, `"Inception Date"`, or `"Commencement"`.
- Manual review creates bottlenecks and introduces human error.
- Downstream systems (billing, claims, compliance) require clean, validated, structured data.
- Validation rules must be enforced consistently — a vessel not in the approved registry, a negative insured value, or inverted policy dates are all business-critical failures.

**What this system solves:**

Given a raw insurance document as plain text, the system automatically:
1. Extracts the five key policy fields using AI
2. Validates the extracted data against four business rules
3. Returns a structured JSON response with pass/fail results per rule

This eliminates manual data entry and provides a consistent, auditable validation pipeline.

---

## 2. What The Platform Does

The platform exposes a single REST endpoint (`POST /validate`) that accepts raw document text and returns structured extraction + validation results.

**Input:** Any unstructured insurance document text

```
MARINE INSURANCE CERTIFICATE
Policy Number: POL-2024-001
Vessel Name: Ocean Explorer
Policy Period: From January 1, 2024 to December 31, 2024
Sum Insured: USD $2,500,000.00
```

**Output:** Structured JSON with extracted fields and per-rule validation

```json
{
  "extracted_data": {
    "policy_number": "POL-2024-001",
    "vessel_name": "Ocean Explorer",
    "policy_start_date": "2024-01-01",
    "policy_end_date": "2024-12-31",
    "insured_value": 2500000.0
  },
  "validation_results": [
    { "rule": "Date Consistency",    "status": "PASS", "message": "End date (2024-12-31) is after start date (2024-01-01)" },
    { "rule": "Insured Value",       "status": "PASS", "message": "Insured value is valid: $2,500,000.00" },
    { "rule": "Vessel Name",         "status": "PASS", "message": "Vessel 'Ocean Explorer' is in the approved registry" },
    { "rule": "Completeness Check",  "status": "PASS", "message": "Policy number is present: POL-2024-001" }
  ]
}
```

**The four validation rules enforced:**

| Rule | Pass Condition | Fail Condition |
|---|---|---|
| Date Consistency | `end_date > start_date` | End before start, same date, or missing |
| Insured Value | `value > 0` | Zero, negative, or missing |
| Vessel Name | Name found in `valid_vessels.json` (case-insensitive) | Not in registry or missing |
| Completeness Check | `policy_number` is present and non-empty | Null or whitespace |

---

## 3. System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT REQUEST                           │
│              POST /validate  { "document_text": "..." }         │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI Application                         │
│                         main.py                                 │
│  ┌─────────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │  CORS Middleware │  │  Lifespan Mgr│  │  Request Logging  │  │
│  └─────────────────┘  └──────────────┘  └───────────────────┘  │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│              DocumentValidationService                          │
│           app/services/document_validation_service.py           │
│                                                                 │
│   Orchestrates the full pipeline:                               │
│   1. Delegates text → AIExtractor                               │
│   2. Passes extracted data → ValidationEngine                   │
│   3. Returns combined ValidationResponse                        │
└──────────────┬──────────────────────────┬───────────────────────┘
               │                          │
               ▼                          ▼
┌──────────────────────────┐  ┌───────────────────────────────────┐
│       AIExtractor        │  │         ValidationEngine          │
│   app/ai_extractor.py    │  │       app/validation.py           │
│                          │  │                                   │
│  - Gemini API client     │  │  - Date Consistency rule          │
│  - Retry logic (3x)      │  │  - Insured Value rule             │
│  - Circuit Breaker       │  │  - Vessel Registry lookup         │
│  - JSON mode extraction  │  │  - Completeness Check rule        │
│  - Structured prompting  │  │  - O(1) set-based registry        │
└──────────┬───────────────┘  └───────────────────────────────────┘
           │
           ▼
┌──────────────────────────┐
│    Google Gemini API     │
│  (external dependency)   │
└──────────────────────────┘
```

**Data flow summary:**

```
Raw Text → [Pydantic Validation] → [AI Extraction] → [Business Rules] → JSON Response
```

---

## 4. System Architecture

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         DOCKER ENVIRONMENT                           │
│                                                                      │
│  ┌─────────────┐     ┌──────────────────────────────────────────┐   │
│  │    nginx    │────▶│           FastAPI App (port 8000)        │   │
│  │  (port 80)  │     │                                          │   │
│  │  Rate limit │     │  ┌────────────┐   ┌──────────────────┐  │   │
│  │  Gzip       │     │  │  /validate │   │    /health       │  │   │
│  │  SSL term.  │     │  │  /docs     │   │    /redoc        │  │   │
│  └─────────────┘     │  └────────────┘   └──────────────────┘  │   │
│                      └──────────────────────────────────────────┘   │
│                                        │                            │
│                                        ▼                            │
│                      ┌──────────────────────────────────────────┐   │
│                      │         Service Layer                    │   │
│                      │  DocumentValidationService               │   │
│                      │  ErrorHandler                            │   │
│                      │  ResponseFormatter                       │   │
│                      └──────────────────────────────────────────┘   │
│                                        │                            │
│                          ┌─────────────┴──────────────┐            │
│                          ▼                            ▼            │
│              ┌───────────────────┐      ┌─────────────────────┐    │
│              │   AIExtractor     │      │  ValidationEngine   │    │
│              │  + CircuitBreaker │      │  + VesselRegistry   │    │
│              └─────────┬─────────┘      └─────────────────────┘    │
│                        │                                            │
└────────────────────────┼────────────────────────────────────────────┘
                         │ HTTPS
                         ▼
              ┌─────────────────────┐
              │  Google Gemini API  │
              │  (external service) │
              └─────────────────────┘
```

### Request Lifecycle

```
Client
  │
  │  POST /validate
  │  { "document_text": "..." }
  ▼
FastAPI Router
  │
  ├─ [1] Pydantic validates DocumentRequest
  │       - min_length=1, max_length=100000
  │       - strips whitespace
  │       - rejects extra fields
  │
  ├─ [2] DocumentValidationService.process_document()
  │       - logs request with unique ID
  │       - tracks processing time
  │
  ├─ [3] AIExtractor.extract_data(text)
  │       │
  │       ├─ CircuitBreaker.call()
  │       │   - CLOSED → allow through
  │       │   - OPEN   → raise AICircuitBreakerError
  │       │   - HALF_OPEN → test one request
  │       │
  │       ├─ Build structured prompt
  │       ├─ Call Gemini API (JSON mode)
  │       ├─ Parse JSON response → ExtractedData
  │       └─ Retry up to 3x on transient failures
  │
  ├─ [4] ValidationEngine.validate(extracted_data)
  │       ├─ _validate_date_consistency()
  │       ├─ _validate_insured_value()
  │       ├─ _validate_vessel_name()
  │       └─ _validate_completeness()
  │
  ├─ [5] ResponseFormatter.format_validation_response()
  │
  └─ [6] Return ValidationResponse (200 OK)
         or ErrorHandler → HTTPException (4xx/5xx)
```

### Component Dependency Graph

```
main.py
  ├── DocumentValidationService
  │     ├── AIExtractor
  │     │     ├── CircuitBreaker
  │     │     └── google.generativeai (Gemini)
  │     └── ValidationEngine
  │           └── valid_vessels.json
  ├── ErrorHandler
  └── ResponseFormatter

Models (app/models.py)
  ├── DocumentRequest      ← API input
  ├── ExtractedData        ← AI output / validation input
  ├── ValidationResult     ← per-rule result
  ├── ValidationResponse   ← API output
  └── ErrorResponse        ← error output
```

---

## 5. Code Structure & Reproducibility

```
insurance-document-validation/
│
├── main.py                          # FastAPI app, routes, lifespan manager
├── valid_vessels.json               # Approved vessel registry (20 vessels)
├── sample_document_pass.txt         # Test document — all rules pass
├── sample_document_fail.txt         # Test document — all rules fail
│
├── app/
│   ├── __init__.py
│   ├── models.py                    # Pydantic request/response models
│   ├── validation.py                # ValidationEngine — 4 business rules
│   ├── ai_extractor.py              # AIExtractor + CircuitBreaker
│   └── services/
│       ├── __init__.py
│       ├── document_validation_service.py  # Orchestration layer
│       ├── error_handler.py                # Centralized error handling
│       └── response_formatter.py           # Response formatting utilities
│
├── tests/
│   ├── conftest.py                  # Shared fixtures, test env setup
│   ├── test_validation_engine.py    # Unit tests — all 4 validation rules
│   ├── test_ai_extractor.py         # Unit tests — AI extraction + circuit breaker
│   ├── test_models.py               # Unit tests — Pydantic model validation
│   ├── test_api_integration.py      # Integration tests — full request/response cycle
│   ├── test_config.py               # Configuration tests
│   ├── test_fixtures.py             # Fixture validation tests
│   ├── test_performance_load.py     # Load/performance tests
│   ├── test_real_sample_documents.py       # Tests against sample_document_*.txt
│   └── test_sample_documents_integration.py
│
├── docker/
│   └── nginx.conf                   # Nginx reverse proxy config
├── scripts/
│   ├── dev.py                       # Python dev helper script
│   ├── dev.bat                      # Windows dev helper
│   └── docker.py                    # Docker management script
├── docs/
│   ├── API.md                       # Full API reference
│   └── DEPLOYMENT.md                # Deployment guide
│
├── Dockerfile                       # Multi-stage build (builder + production)
├── docker-compose.yml               # Dev + prod + nginx profiles
├── pyproject.toml                   # Project metadata + dependencies
├── requirements.txt                 # Production dependencies
├── requirements-dev.txt             # Dev dependencies
├── Makefile                         # Developer convenience commands
├── pytest.ini                       # Test configuration
├── .coveragerc                      # Coverage configuration
└── .pre-commit-config.yaml          # Pre-commit hooks (black, ruff)
```

**Reproducibility guarantees:**

- All dependencies are pinned with minimum versions in `pyproject.toml` and `requirements.txt`
- Docker multi-stage build ensures identical environments across machines
- `.env.example` documents every required and optional environment variable
- `conftest.py` sets deterministic test environment variables for every test session
- Pre-commit hooks enforce consistent formatting (black) and linting (ruff) before every commit

---

## 6. Core Logic Deep Dive

### 6.1 AI Extraction Pipeline

The `AIExtractor` class in `app/ai_extractor.py` handles all communication with Google Gemini.

**Extraction flow:**

```
document_text (raw string)
        │
        ▼
  Build structured prompt
  ┌─────────────────────────────────────────────────────┐
  │ "Extract the following fields from this insurance   │
  │  document and return ONLY valid JSON:               │
  │  - policy_number (string or null)                   │
  │  - vessel_name (string or null)                     │
  │  - policy_start_date (YYYY-MM-DD or null)           │
  │  - policy_end_date (YYYY-MM-DD or null)             │
  │  - insured_value (float or null)                    │
  │  Document: {document_text}"                         │
  └─────────────────────────────────────────────────────┘
        │
        ▼
  CircuitBreaker.call(gemini_api_call)
        │
        ├── CLOSED state → call Gemini API (JSON mode)
        │         │
        │         ├── Success → parse JSON → ExtractedData
        │         └── Failure → increment failure_count
        │                   └── failure_count >= 5 → OPEN circuit
        │
        ├── OPEN state → raise AICircuitBreakerError immediately
        │         └── after 60s → transition to HALF_OPEN
        │
        └── HALF_OPEN state → allow one test request
                  ├── Success → reset to CLOSED
                  └── Failure → back to OPEN
```

**Circuit Breaker state machine:**

```
         failures >= threshold
  CLOSED ──────────────────────▶ OPEN
    ▲                              │
    │  success                     │ recovery_timeout elapsed
    │                              ▼
  HALF_OPEN ◀────────────────── HALF_OPEN
    │  failure
    └──────────────────────────▶ OPEN
```

**Retry logic:**

```python
# Retries up to MAX_RETRIES (default: 3) on transient API failures
# Uses exponential backoff between attempts
# Only retries on AIAPIError, not on AIResponseError (malformed response)
```

### 6.2 Validation Engine

The `ValidationEngine` in `app/validation.py` runs four independent rules against the `ExtractedData` object.

**Rule execution:**

```
ExtractedData
      │
      ├──▶ _validate_date_consistency()
      │         ├── Both dates present?  No  → FAIL "Missing date(s)"
      │         ├── Parse ISO dates
      │         ├── end_date > start_date?  Yes → PASS
      │         └── end_date <= start_date? Yes → FAIL "End must be after start"
      │
      ├──▶ _validate_insured_value()
      │         ├── value is None?  → FAIL "Missing insured value"
      │         ├── value > 0?      → PASS
      │         └── value <= 0?     → FAIL "Must be greater than zero"
      │
      ├──▶ _validate_vessel_name()
      │         ├── vessel_name is None?  → FAIL "Missing vessel name"
      │         ├── vessel_name.lower() in self._vessel_registry?
      │         │       Yes → PASS
      │         └──     No  → FAIL "Not in approved registry"
      │
      └──▶ _validate_completeness()
                ├── policy_number is None or empty?  → FAIL
                └── policy_number present?           → PASS

      Returns: List[ValidationResult]  (always 4 results)
```

**Vessel registry lookup:**

The registry is loaded once at startup from `valid_vessels.json` into a Python `set` with all names lowercased. This gives O(1) average-case lookup regardless of registry size.

```python
# Load once at startup
self._vessel_registry = {vessel.lower().strip() for vessel in vessel_data}

# O(1) lookup at validation time
vessel_name.lower().strip() in self._vessel_registry
```

### 6.3 Service Orchestration

`DocumentValidationService` is the single entry point for the full pipeline:

```python
async def process_document(document_text: str) -> ValidationResponse:
    # 1. Extract structured data via AI
    extracted_data = await self.ai_extractor.extract_data(document_text)

    # 2. Run all validation rules
    validation_results = self.validation_engine.validate(extracted_data)

    # 3. Return combined response
    return ValidationResponse(
        extracted_data=extracted_data,
        validation_results=validation_results
    )
```

The service also tracks internal statistics (total requests, failures, average processing time) and delegates all error classification to `ErrorHandler`.

### 6.4 Error Handling Hierarchy

```
Exception
  └── AIExtractorError
        ├── AIAPIError              → HTTP 502 Bad Gateway
        ├── AIResponseError         → HTTP 502 Bad Gateway
        └── AICircuitBreakerError   → HTTP 503 Service Unavailable

  └── DocumentValidationServiceError
        ├── ServiceConfigurationError  → HTTP 500 Internal Server Error
        └── DocumentProcessingError
              ├── (empty/invalid input) → HTTP 400 Bad Request
              └── (processing failure)  → HTTP 500 Internal Server Error

  └── pydantic.ValidationError        → HTTP 422 Unprocessable Entity
  └── Exception (unexpected)          → HTTP 500 Internal Server Error
```

### 6.5 Pydantic Models

```
DocumentRequest
  └── document_text: str  (min=1, max=100000, stripped, no extra fields)

ExtractedData
  ├── policy_number:      Optional[str]
  ├── vessel_name:        Optional[str]
  ├── policy_start_date:  Optional[str]  (YYYY-MM-DD)
  ├── policy_end_date:    Optional[str]  (YYYY-MM-DD)
  └── insured_value:      Optional[float]  (ge=0)

ValidationResult
  ├── rule:    str
  ├── status:  Literal["PASS", "FAIL"]
  └── message: str

ValidationResponse
  ├── extracted_data:     ExtractedData
  └── validation_results: List[ValidationResult]

ErrorResponse
  ├── error:     str
  ├── detail:    str
  └── timestamp: str
```

---

## 7. Architecture Decisions

### Why FastAPI?

FastAPI was chosen over Flask or Django REST Framework for three reasons:
- Native async support — critical for non-blocking Gemini API calls
- Automatic OpenAPI/Swagger docs generated from Pydantic models with zero extra code
- Pydantic v2 integration for request validation at the framework level

### Why Google Gemini over other LLMs?

- Gemini supports a native JSON response mode, which eliminates the need to parse markdown code blocks or handle malformed outputs
- The `google-generativeai` SDK is well-maintained and has a straightforward async interface
- Cost-effective for structured extraction tasks at this scale

### Why a Circuit Breaker?

The Gemini API is an external dependency. Without a circuit breaker, a sustained API outage would cause every request to wait for the full timeout before failing — degrading the entire service. The circuit breaker:
- Fails fast when the API is known to be down (OPEN state)
- Automatically recovers when the API comes back (HALF_OPEN → CLOSED)
- Prevents thundering herd on recovery

### Why a separate Service Layer?

`DocumentValidationService` sits between the FastAPI route handlers and the core logic components. This separation means:
- Route handlers stay thin (request parsing + response returning only)
- Business logic is testable without spinning up the HTTP server
- Error handling, logging, and statistics are centralized in one place

### Why a Set for vessel registry?

A `set` with lowercased vessel names gives O(1) average lookup vs O(n) for a list. For a registry of 20 vessels this is negligible, but the pattern scales correctly if the registry grows to thousands of entries.

### Why multi-stage Docker build?

The `builder` stage installs all build tools and compiles dependencies. The `production` stage copies only the compiled virtual environment — resulting in a smaller final image with no build tools, reducing attack surface and image size.

### Why Pydantic `extra='forbid'`?

Setting `extra='forbid'` on request models means any unexpected fields in the request body cause an immediate 422 error. This prevents silent data loss and makes the API contract explicit.

---

## 8. Performance Optimizations

### Startup-time optimizations

| Optimization | Where | Impact |
|---|---|---|
| Vessel registry loaded once into a `set` at startup | `ValidationEngine.__init__` | Eliminates file I/O on every request |
| Gemini client initialized once via lifespan manager | `main.py` lifespan | Avoids repeated SDK initialization overhead |
| Service instances created once and reused | `main.py` globals | No per-request object construction |

### Request-time optimizations

| Optimization | Where | Impact |
|---|---|---|
| O(1) vessel registry lookup | `ValidationEngine._validate_vessel_name` | Constant time regardless of registry size |
| Async Gemini API call | `AIExtractor.extract_data` | Non-blocking — other requests can be served while waiting |
| Pydantic v2 validation | `DocumentRequest` | ~5-10x faster than Pydantic v1 for model validation |
| Input size cap (100KB) | `DocumentRequest.document_text` | Prevents oversized payloads from reaching the AI API |

### Resilience optimizations

| Optimization | Where | Impact |
|---|---|---|
| Circuit breaker (threshold=5, timeout=60s) | `CircuitBreaker` | Fail-fast during outages, auto-recovery |
| Retry with backoff (max 3 attempts) | `AIExtractor` | Handles transient API errors transparently |
| Health check endpoint | `GET /health` | Enables load balancer health monitoring |
| Docker healthcheck | `docker-compose.yml` | Auto-restart on container failure |

### Infrastructure optimizations

```nginx
# nginx.conf — key performance settings
worker_processes auto;           # Scale to available CPU cores
keepalive_timeout 65;            # Reuse connections
gzip on;                         # Compress JSON responses
gzip_types application/json;

# Rate limiting — prevents abuse
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
limit_req zone=api burst=20 nodelay;
```

---

## 9. Setup Instructions

### Prerequisites

- Python 3.9+
- A Google Gemini API key — [get one here](https://makersuite.google.com/app/apikey)
- Docker + Docker Compose (optional, for containerized setup)

### Option A: Local Python Setup

**1. Clone and create a virtual environment**

```bash
git clone <repository-url>
cd insurance-document-validation

python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate
```

**2. Install dependencies**

```bash
pip install -e ".[dev]"
# or
make install
```

**3. Configure environment**

```bash
cp .env.example .env
```

Edit `.env` and set your values:

```dotenv
# Required
GEMINI_API_KEY=your_gemini_api_key_here

# Optional (defaults shown)
LOG_LEVEL=INFO
MAX_RETRIES=3
VESSEL_REGISTRY_PATH=./valid_vessels.json
HOST=0.0.0.0
PORT=8000
```

**4. Run the server**

```bash
make serve
# or
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- `http://localhost:8000` — base URL
- `http://localhost:8000/docs` — Swagger UI
- `http://localhost:8000/redoc` — ReDoc
- `http://localhost:8000/health` — health check

---

### Option B: Docker Setup

**Development (with hot reload):**

```bash
# Copy and configure environment
cp .env.example .env
# Set GEMINI_API_KEY in .env

# Start the development container
docker-compose up -d

# View logs
docker-compose logs -f app
```

**Production build:**

```bash
# Build production image
docker build --target production -t insurance-validation:prod .

# Run production container
docker run -d \
  --name insurance-validation \
  -p 8000:8000 \
  -e GEMINI_API_KEY=your_api_key \
  --restart unless-stopped \
  insurance-validation:prod
```

**Full stack with nginx:**

```bash
docker-compose --profile production --profile proxy up -d
```

---

### Option C: Demo Mode (no API key required)

```bash
DEMO_MODE=true uvicorn main:app --reload
```

Demo mode uses mock AI responses — useful for testing the validation pipeline without a Gemini API key.

---

### Running Tests

```bash
# Run all tests
make test
# or
pytest

# Run with coverage report
make test-cov
# or
pytest --cov=app --cov-report=term-missing --cov-report=html

# Run a specific test file
pytest tests/test_validation_engine.py -v

# Run a specific test
pytest tests/test_validation_engine.py::TestValidationEngine::test_validate_date_consistency_pass -v
```

Coverage report is generated at `htmlcov/index.html`.

---

### Code Quality

```bash
# Format code
make format        # runs black

# Lint
make lint          # runs ruff

# Auto-fix lint issues
make fix           # runs ruff --fix

# Run all checks (format + lint + tests with coverage)
make check-all

# Install pre-commit hooks (runs black + ruff on every commit)
make pre-commit
```

---

## 10. API Reference

### POST /validate

Extracts structured data from an insurance document and validates it against business rules.

**Request**

```
POST /validate
Content-Type: application/json
```

```json
{
  "document_text": "string (required, 1–100000 characters)"
}
```

**Response 200 OK**

```json
{
  "extracted_data": {
    "policy_number":      "string | null",
    "vessel_name":        "string | null",
    "policy_start_date":  "YYYY-MM-DD | null",
    "policy_end_date":    "YYYY-MM-DD | null",
    "insured_value":      "number | null"
  },
  "validation_results": [
    {
      "rule":    "string",
      "status":  "PASS | FAIL",
      "message": "string"
    }
  ]
}
```

**Example — all rules pass:**

```bash
curl -X POST http://localhost:8000/validate \
  -H "Content-Type: application/json" \
  -d '{
    "document_text": "Policy Number: POL-2024-001\nVessel Name: Ocean Explorer\nPolicy Period: From January 1, 2024 to December 31, 2024\nSum Insured: $2,500,000"
  }'
```

```json
{
  "extracted_data": {
    "policy_number": "POL-2024-001",
    "vessel_name": "Ocean Explorer",
    "policy_start_date": "2024-01-01",
    "policy_end_date": "2024-12-31",
    "insured_value": 2500000.0
  },
  "validation_results": [
    { "rule": "Date Consistency",   "status": "PASS", "message": "Policy end date (2024-12-31) is after start date (2024-01-01)" },
    { "rule": "Insured Value",      "status": "PASS", "message": "Insured value is valid: $2,500,000.00" },
    { "rule": "Vessel Name",        "status": "PASS", "message": "Vessel 'Ocean Explorer' is in the approved registry" },
    { "rule": "Completeness Check", "status": "PASS", "message": "Policy number is present: POL-2024-001" }
  ]
}
```

**Example — all rules fail:**

```bash
curl -X POST http://localhost:8000/validate \
  -H "Content-Type: application/json" \
  -d '{
    "document_text": "Vessel: Unknown Ship\nStart: 2024-12-31\nEnd: 2024-01-01\nValue: -500000"
  }'
```

```json
{
  "extracted_data": {
    "policy_number": null,
    "vessel_name": "Unknown Ship",
    "policy_start_date": "2024-12-31",
    "policy_end_date": "2024-01-01",
    "insured_value": -500000.0
  },
  "validation_results": [
    { "rule": "Date Consistency",   "status": "FAIL", "message": "Policy end date must be after start date" },
    { "rule": "Insured Value",      "status": "FAIL", "message": "Insured value must be greater than zero, got: -500000.0" },
    { "rule": "Vessel Name",        "status": "FAIL", "message": "Vessel 'Unknown Ship' is not in the approved registry" },
    { "rule": "Completeness Check", "status": "FAIL", "message": "Policy number is missing or empty" }
  ]
}
```

---

### GET /health

Health check endpoint for load balancers and monitoring.

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

---

### Error Responses

All errors follow this structure:

```json
{
  "error": "Error Type",
  "detail": "Human-readable description",
  "timestamp": "ISO 8601 timestamp",
  "request_id": "unique-request-id",
  "recovery_suggestion": "Optional guidance"
}
```

| HTTP Status | Cause |
|---|---|
| 400 Bad Request | Empty document text or invalid input |
| 422 Unprocessable Entity | Pydantic validation failure (missing field, wrong type) |
| 500 Internal Server Error | Unexpected processing failure |
| 502 Bad Gateway | Gemini API returned an error or malformed response |
| 503 Service Unavailable | Circuit breaker is OPEN (AI service down) |

---

### Interactive Docs

| URL | Description |
|---|---|
| `http://localhost:8000/docs` | Swagger UI — try requests in the browser |
| `http://localhost:8000/redoc` | ReDoc — clean reference documentation |

---

### Vessel Registry

The approved vessel registry is stored in `valid_vessels.json`. Current entries:

```
Ocean Explorer      Sea Voyager         Maritime Princess   Blue Horizon
Coastal Guardian    Deep Water Navigator Atlantic Cruiser    Pacific Wanderer
Northern Star       Southern Cross      Wind Chaser         Wave Rider
Storm Breaker       Calm Waters         Swift Current       Steady Sail
Harbor Master       Port Authority      Lighthouse Keeper   Anchor Point
```

Matching is case-insensitive. To add vessels, edit `valid_vessels.json` — the registry reloads on application restart (or call `validation_engine.refresh_vessel_registry()` at runtime).

---

## 11. Known Limitations

### AI Extraction Limitations

**Hallucination risk**
Gemini may confidently extract a value that doesn't exist in the document. For example, it might infer a policy number from a certificate number, or guess a date from context. There is no ground-truth comparison — the system trusts the AI's output and validates it, but cannot detect a plausible-but-wrong extraction.

**Date format sensitivity**
The prompt instructs Gemini to return dates in `YYYY-MM-DD` format. Unusual date formats in source documents (e.g. `"1st January, 2024"`, `"01/01/24"`, Roman numerals) may be misinterpreted or returned in a non-ISO format, causing the date consistency validation to fail with a parse error rather than a meaningful message.

**Currency and numeric extraction**
Insured values with non-standard formatting (e.g. `"USD 2.5M"`, `"two million five hundred thousand dollars"`, values in non-USD currencies) may not be extracted correctly. The model is prompted to return a plain float, but edge cases exist.

**Multi-language documents**
The system is designed for English-language documents. Non-English documents may produce degraded extraction quality.

**Token limits**
The `document_text` field is capped at 100,000 characters (~25,000 tokens). Very long documents (multi-page PDFs converted to text) may be truncated.

---

### Validation Limitations

**Vessel registry is static**
The registry is a hardcoded JSON file with 20 vessels. There is no admin interface, database, or API to manage it. Adding or removing vessels requires editing the file and restarting the service.

**No partial date validation**
If only one of `policy_start_date` or `policy_end_date` is extracted, the date consistency rule fails with "Missing date(s)" — it does not attempt to validate the single date that was extracted.

**No cross-field business rules**
The four rules are independent. There are no rules that combine fields — for example, there is no check that the policy period is exactly 12 months, or that the insured value is within an acceptable range for the vessel type.

**No duplicate detection**
The same policy number can be submitted multiple times and will pass validation each time. There is no persistence layer to detect duplicates.

---

### Infrastructure Limitations

**No authentication**
The API has no authentication or authorization. Any client with network access can submit documents. In production this would need an API key, OAuth, or mTLS.

**No rate limiting at the application level**
Rate limiting is only implemented at the nginx layer (10 req/s per IP). The application itself has no rate limiting, so if nginx is bypassed, the Gemini API quota could be exhausted.

**No persistence**
The service is fully stateless. Validation results are not stored anywhere. There is no audit trail, no history, and no way to retrieve past results.

**Single Gemini API key**
All requests share one API key. Under high load, Gemini's per-key rate limits could become a bottleneck.

**No PDF/image support**
The API only accepts plain text. Documents in PDF, Word, or image format must be converted to text before submission — this conversion is out of scope.

---

## 12. What I'd Improve With More Time

### Confidence Scoring on Extraction

Currently the system returns extracted values with no indication of how confident the AI was. I'd add a confidence score per field (e.g. `"policy_number_confidence": 0.95`) by prompting Gemini to rate its own certainty, or by running the extraction twice and comparing results. Low-confidence extractions could be flagged for human review rather than auto-validated.

### Persistent Storage + Audit Trail

Add a PostgreSQL database to store every validation request and result. This enables:
- Duplicate policy detection
- Historical reporting (how many documents fail per rule per week?)
- Audit trail for compliance
- Retry failed extractions without resubmitting the document

### Async Batch Processing

For high-volume use cases, add a `POST /validate/batch` endpoint that accepts multiple documents and processes them concurrently using `asyncio.gather`. This would dramatically improve throughput since each Gemini call is I/O-bound.

### Streaming Responses

For large documents, stream the validation results back as they complete using Server-Sent Events or WebSockets. This gives the client immediate feedback on the first completed rule rather than waiting for all four.

### Admin API for Vessel Registry

Replace the static JSON file with a database-backed registry and expose CRUD endpoints:
- `GET /vessels` — list all approved vessels
- `POST /vessels` — add a vessel
- `DELETE /vessels/{name}` — remove a vessel

Changes would take effect immediately without a restart.

### Structured Logging + Observability

Replace the current `logging.basicConfig` setup with structured JSON logging (using `structlog` or `python-json-logger`). Add:
- Prometheus metrics endpoint (`/metrics`) for request counts, latency histograms, error rates
- Distributed tracing with OpenTelemetry
- Sentry integration for error alerting

### Smarter Retry Strategy

The current retry logic retries all `AIAPIError` exceptions uniformly. A better approach would distinguish between:
- Rate limit errors (429) → retry with exponential backoff + jitter
- Server errors (500/503) → retry immediately up to 3x
- Auth errors (401/403) → fail immediately, alert ops

### Document Preprocessing

Add a preprocessing step before AI extraction to:
- Normalize whitespace and encoding
- Strip boilerplate headers/footers
- Detect document language and route to appropriate extraction prompt
- Estimate document quality score (too short, too noisy, etc.)

### Containerized Test Environment

Add a `docker-compose.test.yml` that spins up the full stack with a mock Gemini API server (using `pytest-httpserver` or a custom stub), enabling true end-to-end integration tests without hitting the real API or requiring an API key in CI.

---

## Environment Variables Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `GEMINI_API_KEY` | Yes | — | Google Gemini API key |
| `LOG_LEVEL` | No | `INFO` | Logging level (DEBUG/INFO/WARNING/ERROR) |
| `MAX_RETRIES` | No | `3` | AI API retry attempts |
| `VESSEL_REGISTRY_PATH` | No | `./valid_vessels.json` | Path to vessel registry file |
| `HOST` | No | `0.0.0.0` | Server bind host |
| `PORT` | No | `8000` | Server bind port |
| `DEBUG` | No | `false` | Enable debug mode |
| `DEMO_MODE` | No | `false` | Use mock AI responses (no API key needed) |
| `AI_TIMEOUT` | No | `30.0` | Gemini API timeout in seconds |
| `CIRCUIT_BREAKER_THRESHOLD` | No | `5` | Failures before opening circuit |
| `CIRCUIT_BREAKER_TIMEOUT` | No | `60` | Seconds before attempting circuit reset |

---

## Quick Reference

```bash
make install      # Install dependencies
make serve        # Start dev server (http://localhost:8000)
make test         # Run tests
make test-cov     # Run tests with coverage report
make format       # Format with black
make lint         # Lint with ruff
make fix          # Auto-fix lint issues
make check-all    # Format + lint + test-cov
make clean        # Remove cache and coverage files
```

---

*Python 3.9+ · FastAPI · Pydantic v2 · Google Gemini · Docker*
