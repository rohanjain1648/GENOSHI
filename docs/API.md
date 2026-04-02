# API Documentation

## Overview

The Insurance Document Validation API provides endpoints for validating insurance documents using AI extraction and business rule validation.

## Base URL

```
http://localhost:8000
```

## Authentication

Currently, the API does not require authentication. The Gemini API key is configured server-side via environment variables.

## Content Type

All requests and responses use `application/json` content type.

## Endpoints

### POST /validate

Validates insurance document text and returns extracted data with validation results.

#### Request

**URL:** `POST /validate`

**Headers:**
```
Content-Type: application/json
```

**Body:**
```json
{
  "document_text": "string (required, min_length=1)"
}
```

**Example Request:**
```bash
curl -X POST "http://localhost:8000/validate" \
  -H "Content-Type: application/json" \
  -d '{
    "document_text": "Policy Number: POL123456\nVessel Name: Ocean Explorer\nPolicy Start Date: 2024-01-01\nPolicy End Date: 2024-12-31\nInsured Value: 500000"
  }'
```

#### Response

**Success Response (200 OK):**
```json
{
  "extracted_data": {
    "policy_number": "string|null",
    "vessel_name": "string|null", 
    "policy_start_date": "string|null",
    "policy_end_date": "string|null",
    "insured_value": "number|null"
  },
  "validation_results": [
    {
      "rule": "string",
      "status": "PASS|FAIL",
      "message": "string"
    }
  ]
}
```

**Example Success Response:**
```json
{
  "extracted_data": {
    "policy_number": "POL123456",
    "vessel_name": "Ocean Explorer",
    "policy_start_date": "2024-01-01",
    "policy_end_date": "2024-12-31",
    "insured_value": 500000.0
  },
  "validation_results": [
    {
      "rule": "policy_number_completeness",
      "status": "PASS",
      "message": "Policy number is present and valid"
    },
    {
      "rule": "date_consistency", 
      "status": "PASS",
      "message": "Policy end date is after start date"
    },
    {
      "rule": "insured_value_positive",
      "status": "PASS",
      "message": "Insured value is positive"
    },
    {
      "rule": "vessel_name_registry",
      "status": "PASS",
      "message": "Vessel name found in approved registry"
    }
  ]
}
```

#### Error Responses

**400 Bad Request:**
```json
{
  "error": "Bad Request",
  "detail": "Invalid request format or missing required fields",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

**422 Unprocessable Entity:**
```json
{
  "detail": [
    {
      "loc": ["body", "document_text"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

**500 Internal Server Error:**
```json
{
  "error": "Internal Server Error",
  "detail": "AI service temporarily unavailable",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### GET /health

Health check endpoint for monitoring and load balancers.

#### Request

**URL:** `GET /health`

**Example Request:**
```bash
curl -X GET "http://localhost:8000/health"
```

#### Response

**Success Response (200 OK):**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### GET /docs

Interactive API documentation (Swagger UI).

**URL:** `GET /docs`

Opens the Swagger UI interface in your browser.

### GET /redoc

Alternative API documentation (ReDoc).

**URL:** `GET /redoc`

Opens the ReDoc interface in your browser.

## Validation Rules

The API applies the following validation rules to extracted data:

### 1. Policy Number Completeness
- **Rule ID:** `policy_number_completeness`
- **Description:** Validates that policy number is present and not empty
- **Pass Condition:** Policy number is not null or empty string
- **Fail Condition:** Policy number is null, empty, or whitespace only

### 2. Date Consistency
- **Rule ID:** `date_consistency`
- **Description:** Validates that policy end date is after start date
- **Pass Condition:** Both dates are valid and end date > start date
- **Fail Condition:** Invalid dates or end date <= start date

### 3. Insured Value Positive
- **Rule ID:** `insured_value_positive`
- **Description:** Validates that insured value is a positive number
- **Pass Condition:** Insured value > 0
- **Fail Condition:** Insured value <= 0 or not a number

### 4. Vessel Name Registry
- **Rule ID:** `vessel_name_registry`
- **Description:** Validates that vessel name exists in approved registry
- **Pass Condition:** Vessel name found in valid_vessels.json (case-insensitive)
- **Fail Condition:** Vessel name not found in registry

## Data Extraction

The API uses Google's Gemini AI to extract the following fields from document text:

- **policy_number**: Insurance policy identifier
- **vessel_name**: Name of the insured vessel
- **policy_start_date**: Policy effective start date (ISO format: YYYY-MM-DD)
- **policy_end_date**: Policy expiration date (ISO format: YYYY-MM-DD)
- **insured_value**: Monetary value of insurance coverage (numeric)

## Error Handling

The API implements comprehensive error handling:

### Client Errors (4xx)
- **400 Bad Request**: Malformed request or invalid JSON
- **422 Unprocessable Entity**: Request validation failed (Pydantic validation errors)

### Server Errors (5xx)
- **500 Internal Server Error**: AI service failures, validation errors, or unexpected exceptions

### Error Response Format
All error responses follow this structure:
```json
{
  "error": "Error Type",
  "detail": "Detailed error message",
  "timestamp": "ISO timestamp"
}
```

## Rate Limiting

Currently, no rate limiting is implemented at the API level. However, the underlying Gemini API may have rate limits that could affect response times.

## Examples

### Example 1: Valid Document

**Request:**
```json
{
  "document_text": "Marine Insurance Policy\nPolicy Number: POL-2024-001\nVessel: Sea Breeze\nEffective Date: 2024-01-15\nExpiration Date: 2024-12-15\nCoverage Amount: $750,000"
}
```

**Response:**
```json
{
  "extracted_data": {
    "policy_number": "POL-2024-001",
    "vessel_name": "Sea Breeze",
    "policy_start_date": "2024-01-15",
    "policy_end_date": "2024-12-15",
    "insured_value": 750000.0
  },
  "validation_results": [
    {
      "rule": "policy_number_completeness",
      "status": "PASS",
      "message": "Policy number is present and valid"
    },
    {
      "rule": "date_consistency",
      "status": "PASS",
      "message": "Policy end date is after start date"
    },
    {
      "rule": "insured_value_positive",
      "status": "PASS",
      "message": "Insured value is positive"
    },
    {
      "rule": "vessel_name_registry",
      "status": "PASS",
      "message": "Vessel name found in approved registry"
    }
  ]
}
```

### Example 2: Document with Validation Failures

**Request:**
```json
{
  "document_text": "Insurance Document\nVessel: Unknown Ship\nStart: 2024-06-01\nEnd: 2024-03-01\nValue: -1000"
}
```

**Response:**
```json
{
  "extracted_data": {
    "policy_number": null,
    "vessel_name": "Unknown Ship",
    "policy_start_date": "2024-06-01",
    "policy_end_date": "2024-03-01",
    "insured_value": -1000.0
  },
  "validation_results": [
    {
      "rule": "policy_number_completeness",
      "status": "FAIL",
      "message": "Policy number is missing or empty"
    },
    {
      "rule": "date_consistency",
      "status": "FAIL",
      "message": "Policy end date must be after start date"
    },
    {
      "rule": "insured_value_positive",
      "status": "FAIL",
      "message": "Insured value must be positive"
    },
    {
      "rule": "vessel_name_registry",
      "status": "FAIL",
      "message": "Vessel name not found in approved registry"
    }
  ]
}
```

## Testing the API

### Using curl

```bash
# Test validation endpoint
curl -X POST "http://localhost:8000/validate" \
  -H "Content-Type: application/json" \
  -d '{"document_text": "Your document text here"}'

# Test health endpoint
curl -X GET "http://localhost:8000/health"
```

### Using Python requests

```python
import requests

# Test validation
response = requests.post(
    "http://localhost:8000/validate",
    json={"document_text": "Policy Number: POL123..."}
)
print(response.json())

# Test health
health = requests.get("http://localhost:8000/health")
print(health.json())
```

### Using JavaScript fetch

```javascript
// Test validation
fetch('http://localhost:8000/validate', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    document_text: 'Policy Number: POL123...'
  })
})
.then(response => response.json())
.then(data => console.log(data));
```

## Interactive Documentation

For interactive testing and detailed schema information, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`