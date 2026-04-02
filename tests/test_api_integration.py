"""
API integration tests for the Insurance Document Validation service.

Tests cover complete request/response cycle for endpoints,
error scenarios, and proper HTTP status codes with sample documents.
"""

import json
import pytest
from unittest.mock import patch, Mock, AsyncMock
from fastapi.testclient import TestClient
from httpx import AsyncClient
import asyncio

from main import app
from app.models import DocumentRequest, ValidationResponse, ExtractedData, ValidationResult
from app.ai_extractor import AIExtractorError, AIAPIError, AIResponseError
from app.services.document_validation_service import DocumentProcessingError


class TestAPIIntegration:
    """Integration tests for API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client for FastAPI app."""
        return TestClient(app)
    
    @pytest.fixture
    async def async_client(self):
        """Create async test client for FastAPI app."""
        async with AsyncClient(app=app, base_url="http://test") as ac:
            yield ac
    
    @pytest.fixture
    def sample_document_text(self):
        """Sample insurance document text for testing."""
        return """
        MARINE INSURANCE POLICY
        
        Policy Number: POL-2024-001
        Vessel Name: Ocean Explorer
        Policy Period: From January 1, 2024 to December 31, 2024
        Sum Insured: $1,500,000.00
        
        This policy covers the vessel Ocean Explorer for marine risks
        during the policy period specified above.
        """
    
    @pytest.fixture
    def mock_successful_extraction(self):
        """Mock successful AI extraction response."""
        return ExtractedData(
            policy_number="POL-2024-001",
            vessel_name="Ocean Explorer",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1500000.0
        )
    
    @pytest.fixture
    def mock_validation_results_pass(self):
        """Mock validation results with all rules passing."""
        return [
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
                message="Policy number is present: POL-2024-001"
            )
        ]
    
    @pytest.fixture
    def mock_validation_results_mixed(self):
        """Mock validation results with mixed pass/fail outcomes."""
        return [
            ValidationResult(
                rule="Date Consistency",
                status="PASS",
                message="Policy end date (2024-12-31) is after start date (2024-01-01)"
            ),
            ValidationResult(
                rule="Insured Value",
                status="FAIL",
                message="Insured value must be greater than zero, got: -1000.0"
            ),
            ValidationResult(
                rule="Vessel Name",
                status="FAIL",
                message="Vessel name 'Unknown Vessel' is not in the approved registry"
            ),
            ValidationResult(
                rule="Completeness Check",
                status="PASS",
                message="Policy number is present: POL-2024-001"
            )
        ]

    # Root Endpoint Tests
    
    def test_root_endpoint(self, client):
        """Test root endpoint returns API information."""
        response = client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["name"] == "Insurance Document Validation API"
        assert data["version"] == "1.0.0"
        assert data["docs"] == "/docs"
        assert data["health"] == "/health"
    
    # Health Check Endpoint Tests
    
    @patch('main.document_service')
    def test_health_check_healthy(self, mock_service, client):
        """Test health check endpoint when service is healthy."""
        # Mock healthy service
        mock_service.health_check.return_value = {
            "service": "healthy",
            "timestamp": "2024-01-01T00:00:00",
            "components": {
                "ai_extractor": {"status": "healthy"},
                "validation_engine": {"status": "healthy"}
            }
        }
        mock_service.get_service_statistics.return_value = {
            "total_requests": 10,
            "successful_requests": 9,
            "success_rate": 0.9
        }
        
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["service"] == "healthy"
        assert "timestamp" in data
        assert "components" in data
        assert "statistics" in data
        assert "request_id" in data
    
    @patch('main.document_service', None)
    def test_health_check_service_not_initialized(self, client):
        """Test health check when service is not initialized."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "unhealthy"
        assert "Service not initialized" in data["error"]
        assert "request_id" in data
    
    @patch('main.document_service')
    def test_health_check_service_error(self, mock_service, client):
        """Test health check when service raises error."""
        mock_service.health_check.side_effect = Exception("Service error")
        
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "unhealthy"
        assert "Health check failed" in data["error"]

    # Validate Endpoint Tests - Success Cases
    
    @patch('main.document_service')
    def test_validate_document_success_all_pass(
        self, 
        mock_service, 
        client, 
        sample_document_text,
        mock_successful_extraction,
        mock_validation_results_pass
    ):
        """Test successful document validation with all rules passing."""
        # Mock service response
        expected_response = ValidationResponse(
            extracted_data=mock_successful_extraction,
            validation_results=mock_validation_results_pass
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": sample_document_text}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "extracted_data" in data
        assert "validation_results" in data
        
        # Verify extracted data
        extracted = data["extracted_data"]
        assert extracted["policy_number"] == "POL-2024-001"
        assert extracted["vessel_name"] == "Ocean Explorer"
        assert extracted["policy_start_date"] == "2024-01-01"
        assert extracted["policy_end_date"] == "2024-12-31"
        assert extracted["insured_value"] == 1500000.0
        
        # Verify validation results
        results = data["validation_results"]
        assert len(results) == 4
        assert all(result["status"] == "PASS" for result in results)
        
        # Verify response headers
        assert "X-Processing-Time" in response.headers
        assert "X-Request-ID" in response.headers
        
        # Verify service was called correctly
        mock_service.process_document.assert_called_once()
        call_args = mock_service.process_document.call_args
        assert call_args[1]["document_text"] == sample_document_text
        assert "request_id" in call_args[1]
    
    @patch('main.document_service')
    def test_validate_document_success_mixed_results(
        self,
        mock_service,
        client,
        sample_document_text,
        mock_successful_extraction,
        mock_validation_results_mixed
    ):
        """Test successful document validation with mixed pass/fail results."""
        expected_response = ValidationResponse(
            extracted_data=mock_successful_extraction,
            validation_results=mock_validation_results_mixed
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": sample_document_text}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        results = data["validation_results"]
        assert len(results) == 4
        
        # Count pass/fail results
        pass_count = sum(1 for result in results if result["status"] == "PASS")
        fail_count = sum(1 for result in results if result["status"] == "FAIL")
        
        assert pass_count == 2
        assert fail_count == 2
    
    @patch('main.document_service')
    def test_validate_document_partial_extraction(self, mock_service, client):
        """Test validation with partial data extraction."""
        # Mock partial extraction (some fields missing)
        partial_data = ExtractedData(
            policy_number="POL-2024-001",
            vessel_name=None,  # Missing
            policy_start_date="2024-01-01",
            policy_end_date=None,  # Missing
            insured_value=None  # Missing
        )
        
        validation_results = [
            ValidationResult(
                rule="Completeness Check",
                status="PASS",
                message="Policy number is present: POL-2024-001"
            ),
            ValidationResult(
                rule="Vessel Name",
                status="FAIL",
                message="Vessel name is required but was not found or extracted"
            ),
            ValidationResult(
                rule="Date Consistency",
                status="FAIL",
                message="Both policy start date and end date are required"
            ),
            ValidationResult(
                rule="Insured Value",
                status="FAIL",
                message="Insured value is required but was not found or extracted"
            )
        ]
        
        expected_response = ValidationResponse(
            extracted_data=partial_data,
            validation_results=validation_results
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": "Incomplete document with only policy number POL-2024-001"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify partial extraction
        extracted = data["extracted_data"]
        assert extracted["policy_number"] == "POL-2024-001"
        assert extracted["vessel_name"] is None
        assert extracted["insured_value"] is None
        
        # Verify mostly failing validation
        results = data["validation_results"]
        fail_count = sum(1 for result in results if result["status"] == "FAIL")
        assert fail_count == 3

    # Validate Endpoint Tests - Error Cases
    
    def test_validate_document_invalid_request_empty_body(self, client):
        """Test validation with empty request body."""
        response = client.post("/validate", json={})
        
        assert response.status_code == 422  # Unprocessable Entity
        data = response.json()
        
        assert "detail" in data
        # Should indicate missing required field
        assert any("document_text" in str(error) for error in data["detail"])
    
    def test_validate_document_invalid_request_missing_field(self, client):
        """Test validation with missing document_text field."""
        request_data = {"wrong_field": "some text"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 422
        data = response.json()
        
        assert "detail" in data
    
    def test_validate_document_invalid_request_empty_text(self, client):
        """Test validation with empty document text."""
        request_data = {"document_text": ""}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 422
        data = response.json()
        
        assert "detail" in data
    
    def test_validate_document_invalid_request_whitespace_only(self, client):
        """Test validation with whitespace-only document text."""
        request_data = {"document_text": "   \n\t   "}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 422
    
    def test_validate_document_invalid_request_too_large(self, client):
        """Test validation with document text exceeding size limit."""
        # Create document larger than 100KB
        large_text = "x" * (100 * 1024 + 1)
        request_data = {"document_text": large_text}
        
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 422
    
    def test_validate_document_invalid_json(self, client):
        """Test validation with malformed JSON."""
        response = client.post(
            "/validate",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422
    
    @patch('main.document_service', None)
    def test_validate_document_service_not_initialized(self, client):
        """Test validation when service is not initialized."""
        request_data = {"document_text": "Test document"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 503  # Service Unavailable
        data = response.json()
        
        assert "error" in data
        assert "not properly initialized" in data["detail"]
    
    @patch('main.document_service')
    def test_validate_document_processing_error(self, mock_service, client):
        """Test validation with document processing error."""
        mock_service.process_document = AsyncMock(
            side_effect=DocumentProcessingError("AI extraction failed")
        )
        
        request_data = {"document_text": "Test document"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 422
        data = response.json()
        
        assert "error" in data
        assert "AI extraction failed" in data["detail"]
    
    @patch('main.document_service')
    def test_validate_document_service_error(self, mock_service, client):
        """Test validation with internal service error."""
        mock_service.process_document = AsyncMock(
            side_effect=Exception("Internal service error")
        )
        
        request_data = {"document_text": "Test document"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 500
        data = response.json()
        
        assert "error" in data
        assert "Internal Server Error" in data["error"]

    # HTTP Method Tests
    
    def test_validate_endpoint_get_method_not_allowed(self, client):
        """Test that GET method is not allowed on validate endpoint."""
        response = client.get("/validate")
        
        assert response.status_code == 405  # Method Not Allowed
    
    def test_validate_endpoint_put_method_not_allowed(self, client):
        """Test that PUT method is not allowed on validate endpoint."""
        response = client.put("/validate", json={"document_text": "test"})
        
        assert response.status_code == 405
    
    def test_validate_endpoint_delete_method_not_allowed(self, client):
        """Test that DELETE method is not allowed on validate endpoint."""
        response = client.delete("/validate")
        
        assert response.status_code == 405

    # Content Type Tests
    
    def test_validate_document_wrong_content_type(self, client):
        """Test validation with wrong content type."""
        response = client.post(
            "/validate",
            data="document_text=test",
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 422

    # CORS Tests
    
    def test_cors_headers_present(self, client):
        """Test that CORS headers are present in responses."""
        response = client.options("/validate")
        
        # Should have CORS headers
        assert "access-control-allow-origin" in response.headers
        assert "access-control-allow-methods" in response.headers
    
    def test_cors_preflight_request(self, client):
        """Test CORS preflight request handling."""
        response = client.options(
            "/validate",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type"
            }
        )
        
        assert response.status_code == 200

    # Response Format Tests
    
    @patch('main.document_service')
    def test_response_format_validation(
        self,
        mock_service,
        client,
        mock_successful_extraction,
        mock_validation_results_pass
    ):
        """Test that response format matches OpenAPI specification."""
        expected_response = ValidationResponse(
            extracted_data=mock_successful_extraction,
            validation_results=mock_validation_results_pass
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": "Test document"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify top-level structure
        assert set(data.keys()) == {"extracted_data", "validation_results"}
        
        # Verify extracted_data structure
        extracted = data["extracted_data"]
        expected_fields = {
            "policy_number", "vessel_name", "policy_start_date", 
            "policy_end_date", "insured_value"
        }
        assert set(extracted.keys()) == expected_fields
        
        # Verify validation_results structure
        results = data["validation_results"]
        assert isinstance(results, list)
        assert len(results) > 0
        
        for result in results:
            assert set(result.keys()) == {"rule", "status", "message"}
            assert result["status"] in ["PASS", "FAIL"]
            assert isinstance(result["rule"], str)
            assert isinstance(result["message"], str)

    # Error Response Format Tests
    
    @patch('main.document_service')
    def test_error_response_format(self, mock_service, client):
        """Test error response format consistency."""
        mock_service.process_document = AsyncMock(
            side_effect=DocumentProcessingError("Test error")
        )
        
        request_data = {"document_text": "Test document"}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 422
        data = response.json()
        
        # Verify error response structure
        assert "error" in data
        assert "detail" in data
        assert "timestamp" in data
        
        # Verify response headers
        assert "X-Request-ID" in response.headers

    # Async Client Tests
    
    @pytest.mark.asyncio
    @patch('main.document_service')
    async def test_validate_document_async_client(
        self,
        mock_service,
        async_client,
        mock_successful_extraction,
        mock_validation_results_pass
    ):
        """Test validation using async client."""
        expected_response = ValidationResponse(
            extracted_data=mock_successful_extraction,
            validation_results=mock_validation_results_pass
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": "Test document"}
        response = await async_client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "extracted_data" in data
        assert "validation_results" in data

    # Concurrent Request Tests
    
    @pytest.mark.asyncio
    @patch('main.document_service')
    async def test_concurrent_requests(
        self,
        mock_service,
        async_client,
        mock_successful_extraction,
        mock_validation_results_pass
    ):
        """Test handling of concurrent requests."""
        expected_response = ValidationResponse(
            extracted_data=mock_successful_extraction,
            validation_results=mock_validation_results_pass
        )
        
        # Add small delay to simulate processing time
        async def mock_process_document(*args, **kwargs):
            await asyncio.sleep(0.1)
            return expected_response
        
        mock_service.process_document = mock_process_document
        
        # Send multiple concurrent requests
        tasks = []
        for i in range(5):
            request_data = {"document_text": f"Test document {i}"}
            task = async_client.post("/validate", json=request_data)
            tasks.append(task)
        
        responses = await asyncio.gather(*tasks)
        
        # All requests should succeed
        for response in responses:
            assert response.status_code == 200
            data = response.json()
            assert "extracted_data" in data
            assert "validation_results" in data

    # Sample Document Tests
    
    @patch('main.document_service')
    def test_validate_sample_document_pass(self, mock_service, client):
        """Test validation with sample document that should pass all rules."""
        sample_pass_document = """
        MARINE INSURANCE CERTIFICATE
        
        Certificate No: MARINE-2024-PASS-001
        Vessel Name: Ocean Explorer
        Policy Period: 01/01/2024 to 31/12/2024
        Sum Insured: USD 2,500,000.00
        
        This certificate confirms insurance coverage for the above vessel.
        """
        
        # Mock all-pass response
        extracted_data = ExtractedData(
            policy_number="MARINE-2024-PASS-001",
            vessel_name="Ocean Explorer",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=2500000.0
        )
        
        validation_results = [
            ValidationResult(rule="Date Consistency", status="PASS", message="Dates are consistent"),
            ValidationResult(rule="Insured Value", status="PASS", message="Value is valid"),
            ValidationResult(rule="Vessel Name", status="PASS", message="Vessel is approved"),
            ValidationResult(rule="Completeness Check", status="PASS", message="Policy number present")
        ]
        
        expected_response = ValidationResponse(
            extracted_data=extracted_data,
            validation_results=validation_results
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": sample_pass_document}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify all validations pass
        results = data["validation_results"]
        assert all(result["status"] == "PASS" for result in results)
    
    @patch('main.document_service')
    def test_validate_sample_document_fail(self, mock_service, client):
        """Test validation with sample document that should fail some rules."""
        sample_fail_document = """
        MARINE INSURANCE DOCUMENT
        
        Policy: INVALID-POLICY
        Vessel: Unknown Ship
        Period: 31/12/2024 to 01/01/2024  # Invalid date order
        Coverage: -500,000  # Invalid negative value
        """
        
        # Mock mixed results response
        extracted_data = ExtractedData(
            policy_number="INVALID-POLICY",
            vessel_name="Unknown Ship",
            policy_start_date="2024-12-31",
            policy_end_date="2024-01-01",
            insured_value=-500000.0
        )
        
        validation_results = [
            ValidationResult(rule="Date Consistency", status="FAIL", message="End date before start date"),
            ValidationResult(rule="Insured Value", status="FAIL", message="Negative value not allowed"),
            ValidationResult(rule="Vessel Name", status="FAIL", message="Vessel not in registry"),
            ValidationResult(rule="Completeness Check", status="PASS", message="Policy number present")
        ]
        
        expected_response = ValidationResponse(
            extracted_data=extracted_data,
            validation_results=validation_results
        )
        mock_service.process_document = AsyncMock(return_value=expected_response)
        
        request_data = {"document_text": sample_fail_document}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify expected failures
        results = data["validation_results"]
        fail_count = sum(1 for result in results if result["status"] == "FAIL")
        assert fail_count == 3