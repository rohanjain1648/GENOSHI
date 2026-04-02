# Design Document

## Overview

The Insurance Document Validation System is a FastAPI-based microservice that processes unstructured insurance document text through AI extraction and applies business validation rules. The system follows a layered architecture with clear separation of concerns, ensuring maintainability, testability, and scalability.

## Architecture

The system follows a clean architecture pattern with the following layers:

```mermaid
graph TB
    A[FastAPI Router] --> B[Service Layer]
    B --> C[AI Extractor]
    B --> D[Validation Engine]
    C --> E[Gemini API]
    D --> F[Business Rules]
    D --> G[Vessel Registry]
    B --> H[Data Models]
```

### Core Components:
- **API Layer**: FastAPI router handling HTTP requests/responses
- **Service Layer**: Orchestrates AI extraction and validation processes
- **AI Extractor**: Manages Gemini API integration and prompt engineering
- **Validation Engine**: Applies business rules to extracted data
- **Data Models**: Pydantic models for type safety and validation

## Components and Interfaces

### 1. API Layer (`main.py`)

**FastAPI Application Setup:**
- Single POST endpoint `/validate`
- Request/response validation using Pydantic models
- Error handling middleware for graceful failure responses
- CORS configuration for web client integration

**Interface:**
```python
@app.post("/validate", response_model=ValidationResponse)
async def validate_document(request: DocumentRequest) -> ValidationResponse
```

### 2. Data Models (`models.py`)

**Request Model:**
```python
class DocumentRequest(BaseModel):
    document_text: str = Field(..., min_length=1, description="Raw insurance document text")
```

**Response Models:**
```python
class ExtractedData(BaseModel):
    policy_number: Optional[str]
    vessel_name: Optional[str]
    policy_start_date: Optional[str]  # ISO date format
    policy_end_date: Optional[str]    # ISO date format
    insured_value: Optional[float]

class ValidationResult(BaseModel):
    rule: str
    status: Literal["PASS", "FAIL"]
    message: str

class ValidationResponse(BaseModel):
    extracted_data: ExtractedData
    validation_results: List[ValidationResult]
```

### 3. AI Extractor (`ai_extractor.py`)

**Core Functionality:**
- Gemini API client configuration with JSON mode
- Sophisticated prompt engineering for reliable extraction
- Error handling for API failures and malformed responses
- Retry logic for transient failures

**Prompt Strategy:**
The prompt will instruct the AI to act as an expert insurance document parser with specific instructions for:
- Field identification and extraction rules
- Date format standardization (ISO 8601)
- Numeric value parsing and validation
- Handling missing or unclear information

**Interface:**
```python
class AIExtractor:
    async def extract_policy_data(self, document_text: str) -> ExtractedData
```

### 4. Validation Engine (`validation.py`)

**Business Rules Implementation:**
- Date consistency validation using datetime parsing
- Numeric value validation with range checks
- Vessel name lookup against approved registry
- Completeness validation for required fields

**Validation Rules:**
1. **Date Consistency**: Parse dates and verify chronological order
2. **Value Check**: Validate positive numeric values with proper type checking
3. **Vessel Name Match**: Case-insensitive lookup in vessel registry
4. **Completeness Check**: Null/empty string validation

**Interface:**
```python
class ValidationEngine:
    def __init__(self, vessel_registry: List[str])
    def validate_policy_data(self, data: ExtractedData) -> List[ValidationResult]
```

### 5. Service Layer (`service.py`)

**Orchestration Logic:**
- Coordinates AI extraction and validation processes
- Handles cross-cutting concerns like logging and error handling
- Manages the flow from raw text to validated results

**Interface:**
```python
class DocumentValidationService:
    async def process_document(self, document_text: str) -> ValidationResponse
```

## Data Models

### Input Data Flow:
1. Raw document text (string) → AI Extractor
2. Structured JSON → Pydantic ExtractedData model
3. ExtractedData → Validation Engine
4. ValidationResults → Response assembly

### Data Validation Strategy:
- **Input Validation**: Pydantic models with field constraints
- **AI Output Validation**: JSON schema validation with fallback handling
- **Business Logic Validation**: Custom validators for domain-specific rules

### Date Handling:
- Accept various date formats in AI extraction
- Normalize to ISO 8601 format (YYYY-MM-DD)
- Use Python datetime for reliable parsing and comparison

## Error Handling

### Error Categories and Responses:

1. **Client Errors (4xx)**:
   - Invalid request format → 422 Unprocessable Entity
   - Missing required fields → 400 Bad Request
   - Malformed JSON → 400 Bad Request

2. **AI Service Errors**:
   - API key issues → 500 Internal Server Error
   - Rate limiting → 429 Too Many Requests
   - Malformed AI response → 500 Internal Server Error

3. **Validation Errors**:
   - Business rule failures → Included in validation_results (not HTTP errors)
   - Data parsing errors → 500 Internal Server Error

### Error Response Format:
```python
class ErrorResponse(BaseModel):
    error: str
    detail: str
    timestamp: datetime
```

### Retry Strategy:
- Exponential backoff for AI API calls
- Maximum 3 retry attempts
- Circuit breaker pattern for persistent failures

## Testing Strategy

### Unit Testing:
- **Validation Engine**: Test each business rule independently
- **AI Extractor**: Mock Gemini API responses for consistent testing
- **Data Models**: Validate Pydantic model constraints
- **Service Layer**: Test orchestration logic with mocked dependencies

### Integration Testing:
- **API Endpoints**: Full request/response cycle testing
- **AI Integration**: Test with real API calls using test documents
- **End-to-End**: Complete workflow validation

### Test Data Strategy:
- Use provided sample documents (pass/fail scenarios)
- Create edge case test documents
- Mock AI responses for deterministic testing
- Separate test vessel registry for isolation

### Testing Tools:
- **pytest**: Primary testing framework
- **httpx**: Async HTTP client for API testing
- **pytest-asyncio**: Async test support
- **pytest-mock**: Mocking capabilities

### Coverage Goals:
- Minimum 90% code coverage
- 100% coverage for validation logic
- Comprehensive error path testing

## Configuration Management

### Environment Variables:
- `GEMINI_API_KEY`: Required for AI service integration
- `LOG_LEVEL`: Configurable logging level (default: INFO)
- `MAX_RETRIES`: AI API retry configuration (default: 3)
- `VESSEL_REGISTRY_PATH`: Path to vessel list file (default: ./valid_vessels.json)

### Configuration Loading:
- Use `python-dotenv` for .env file support
- Validate required environment variables at startup
- Provide sensible defaults for optional configurations

## Security Considerations

### API Key Management:
- Never log or expose API keys
- Use environment variables exclusively
- Validate API key format at startup

### Input Sanitization:
- Limit document text size (e.g., 100KB max)
- Validate input encoding (UTF-8)
- Prevent injection attacks through input validation

### Data Privacy:
- No persistent storage of document content
- Minimal logging of sensitive information
- Clear data handling policies

## Performance Considerations

### Response Time Targets:
- API response time: < 5 seconds (95th percentile)
- AI extraction: < 3 seconds average
- Validation processing: < 100ms

### Scalability:
- Stateless service design for horizontal scaling
- Async/await pattern for concurrent request handling
- Connection pooling for AI API calls

### Resource Management:
- Memory-efficient document processing
- Proper cleanup of AI client connections
- Configurable timeout values