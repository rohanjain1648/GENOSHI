"""
Run the Insurance Document Validation API with mocked AI responses for testing.

This script allows you to test the API functionality without needing a real Gemini API key.
"""

import os
import uvicorn
from unittest.mock import patch, AsyncMock

# Set a dummy API key to pass validation
os.environ["GEMINI_API_KEY"] = "mock-api-key-for-testing"

# Import after setting environment variable
from main import app
from app.models import ExtractedData, ValidationResult, ValidationResponse


def create_mock_response():
    """Create a mock validation response for testing."""
    return ValidationResponse(
        extracted_data=ExtractedData(
            policy_number="MOCK-2024-001",
            vessel_name="Ocean Explorer",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1500000.0
        ),
        validation_results=[
            ValidationResult(
                rule="Date Consistency",
                status="PASS",
                message="Policy end date (2024-12-31) is after start date (2024-01-01)"
            ),
            ValidationResult(
                rule="Insured Value",
                status="PASS",
                message="Insured value is valid: $1,500,000.00"
            ),
            ValidationResult(
                rule="Vessel Name",
                status="PASS",
                message="Vessel name 'Ocean Explorer' is in the approved registry"
            ),
            ValidationResult(
                rule="Completeness Check",
                status="PASS",
                message="Policy number is present: MOCK-2024-001"
            )
        ]
    )


# Patch the document service to return mock responses
@patch('main.document_service')
def run_mock_server(mock_service):
    """Run the server with mocked document service."""
    
    # Configure the mock service
    mock_service.process_document = AsyncMock(return_value=create_mock_response())
    mock_service.health_check = lambda: {
        "service": "healthy",
        "timestamp": "2024-01-01T00:00:00",
        "components": {
            "ai_extractor": {"status": "healthy (mocked)"},
            "validation_engine": {"status": "healthy"}
        }
    }
    mock_service.get_service_statistics = lambda: {
        "total_requests": 0,
        "successful_requests": 0,
        "failed_requests": 0,
        "success_rate": 0.0,
        "average_processing_time": 0.0
    }
    
    print("🚀 Starting Insurance Document Validation API in MOCK MODE")
    print("📝 This version uses mocked AI responses for testing")
    print("🌐 Server will be available at: http://localhost:8000")
    print("📚 API Documentation: http://localhost:8000/docs")
    print("❤️  Health Check: http://localhost:8000/health")
    print("\n⚠️  Note: This is running with mocked AI responses. For production use, configure a real GEMINI_API_KEY")
    
    # Run the server
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=False,  # Disable reload in mock mode
        log_level="info"
    )


if __name__ == "__main__":
    run_mock_server()