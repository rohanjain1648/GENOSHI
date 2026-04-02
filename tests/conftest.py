"""
Pytest configuration and shared fixtures for the Insurance Document Validation tests.

This module provides:
- Test environment setup and configuration
- Shared fixtures for models, services, and test data
- Mock configurations for external dependencies
- Test coverage and quality gates setup
"""

import json
import os
import pytest
from pathlib import Path
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any, List
import tempfile

from app.models import ExtractedData, ValidationResult, ValidationResponse
from app.validation import ValidationEngine
from app.ai_extractor import AIExtractor
from app.services.document_validation_service import DocumentValidationService


# Test Environment Configuration

@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """
    Set up test environment variables and configuration.
    
    This fixture runs once per test session and ensures consistent
    test environment setup across all test modules.
    """
    # Set test environment variables
    test_env_vars = {
        "GEMINI_API_KEY": "test-api-key-for-testing",
        "LOG_LEVEL": "DEBUG",
        "MAX_RETRIES": "2",
        "AI_TIMEOUT": "5.0",
        "CIRCUIT_BREAKER_THRESHOLD": "3",
        "CIRCUIT_BREAKER_TIMEOUT": "5"
    }
    
    # Store original values to restore later
    original_env = {}
    for key, value in test_env_vars.items():
        original_env[key] = os.environ.get(key)
        os.environ[key] = value
    
    yield
    
    # Restore original environment variables
    for key, original_value in original_env.items():
        if original_value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = original_value


@pytest.fixture(scope="session")
def test_data_dir():
    """Create temporary directory for test data files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)


# Test Data Fixtures

@pytest.fixture
def sample_vessel_registry():
    """Sample vessel registry data for testing."""
    return [
        "Ocean Explorer",
        "Sea Voyager", 
        "Maritime Princess",
        "Blue Horizon",
        "Coastal Guardian",
        "Deep Water Navigator",
        "Test Vessel Alpha",
        "Test Vessel Beta"
    ]


@pytest.fixture
def test_vessel_registry_file(test_data_dir, sample_vessel_registry):
    """Create temporary vessel registry file for testing."""
    registry_file = test_data_dir / "test_vessels.json"
    registry_file.write_text(json.dumps(sample_vessel_registry))
    return str(registry_file)


@pytest.fixture
def sample_extracted_data_complete():
    """Complete sample extracted data for testing."""
    return ExtractedData(
        policy_number="POL-2024-001",
        vessel_name="Ocean Explorer",
        policy_start_date="2024-01-01",
        policy_end_date="2024-12-31",
        insured_value=1500000.0
    )


@pytest.fixture
def sample_extracted_data_partial():
    """Partial sample extracted data for testing."""
    return ExtractedData(
        policy_number="POL-2024-002",
        vessel_name=None,
        policy_start_date="2024-01-01",
        policy_end_date=None,
        insured_value=None
    )


@pytest.fixture
def sample_extracted_data_invalid():
    """Invalid sample extracted data for testing."""
    return ExtractedData(
        policy_number=None,
        vessel_name="Unknown Vessel",
        policy_start_date="2024-12-31",  # End before start
        policy_end_date="2024-01-01",
        insured_value=-1000.0  # Negative value
    )


@pytest.fixture
def sample_validation_results_all_pass():
    """Sample validation results with all rules passing."""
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
def sample_validation_results_all_fail():
    """Sample validation results with all rules failing."""
    return [
        ValidationResult(
            rule="Date Consistency",
            status="FAIL",
            message="Policy end date (2024-01-01) must be after start date (2024-12-31)"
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
            status="FAIL",
            message="Policy number is required but was not found or extracted"
        )
    ]


@pytest.fixture
def sample_validation_results_mixed():
    """Sample validation results with mixed pass/fail outcomes."""
    return [
        ValidationResult(
            rule="Date Consistency",
            status="PASS",
            message="Policy end date (2024-12-31) is after start date (2024-01-01)"
        ),
        ValidationResult(
            rule="Insured Value",
            status="FAIL",
            message="Insured value must be greater than zero, got: -500.0"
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


@pytest.fixture
def sample_validation_response_success(sample_extracted_data_complete, sample_validation_results_all_pass):
    """Sample successful validation response."""
    return ValidationResponse(
        extracted_data=sample_extracted_data_complete,
        validation_results=sample_validation_results_all_pass
    )


@pytest.fixture
def sample_validation_response_mixed(sample_extracted_data_complete, sample_validation_results_mixed):
    """Sample validation response with mixed results."""
    return ValidationResponse(
        extracted_data=sample_extracted_data_complete,
        validation_results=sample_validation_results_mixed
    )


# Document Text Fixtures

@pytest.fixture
def sample_document_text_complete():
    """Complete sample insurance document text."""
    return """
    MARINE INSURANCE POLICY CERTIFICATE
    
    Policy Number: POL-2024-001
    Certificate Number: CERT-2024-001
    
    VESSEL INFORMATION
    Vessel Name: Ocean Explorer
    Vessel Type: Motor Yacht
    Flag: United States
    
    POLICY DETAILS
    Policy Period: From January 1, 2024 to December 31, 2024
    Coverage Type: Hull and Machinery
    Sum Insured: USD $1,500,000.00
    
    COVERAGE AREAS
    Worldwide including inland waters
    
    This certificate confirms that the above vessel is insured
    under our marine insurance policy for the period specified.
    
    Issued: January 1, 2024
    """


@pytest.fixture
def sample_document_text_minimal():
    """Minimal sample insurance document text."""
    return """
    Policy: POL-2024-002
    Vessel: Sea Voyager
    Period: 2024-01-01 to 2024-12-31
    Value: $750,000
    """


@pytest.fixture
def sample_document_text_incomplete():
    """Incomplete sample insurance document text."""
    return """
    MARINE INSURANCE DOCUMENT
    
    Policy Number: POL-2024-003
    
    Some vessel information is missing.
    Coverage details are not specified.
    """


@pytest.fixture
def sample_document_text_invalid_data():
    """Sample document with invalid data."""
    return """
    MARINE INSURANCE POLICY
    
    Policy Number: 
    Vessel Name: Unknown Ship Not In Registry
    Policy Period: From December 31, 2024 to January 1, 2024
    Sum Insured: -$500,000.00
    
    This document contains invalid data for testing.
    """


# Mock Service Fixtures

@pytest.fixture
def mock_validation_engine(test_vessel_registry_file):
    """Mock ValidationEngine for testing."""
    with patch('app.validation.ValidationEngine') as mock_class:
        mock_instance = Mock(spec=ValidationEngine)
        mock_instance._vessel_registry = {"ocean explorer", "sea voyager", "maritime princess", "test vessel alpha"}
        mock_instance.validate_policy_data = Mock()
        mock_instance.refresh_vessel_registry = Mock()
        mock_class.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_ai_extractor():
    """Mock AIExtractor for testing."""
    with patch('app.ai_extractor.AIExtractor') as mock_class:
        mock_instance = Mock(spec=AIExtractor)
        mock_instance.extract_policy_data = AsyncMock()
        mock_instance.get_client_info = Mock(return_value={
            "model_name": "gemini-1.5-flash",
            "timeout": 30.0,
            "max_retries": 3,
            "api_key_configured": True,
            "circuit_breaker_state": "CLOSED",
            "circuit_breaker_failures": 0
        })
        mock_instance.get_statistics = Mock(return_value={
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "success_rate": 0.0,
            "average_response_time": 0.0,
            "circuit_breaker_state": "CLOSED"
        })
        mock_instance.reset_statistics = Mock()
        mock_class.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_document_service(mock_ai_extractor, mock_validation_engine):
    """Mock DocumentValidationService for testing."""
    with patch('app.services.document_validation_service.DocumentValidationService') as mock_class:
        mock_instance = Mock(spec=DocumentValidationService)
        mock_instance.ai_extractor = mock_ai_extractor
        mock_instance.validation_engine = mock_validation_engine
        mock_instance.process_document = AsyncMock()
        mock_instance.health_check = Mock(return_value={
            "service": "healthy",
            "timestamp": "2024-01-01T00:00:00",
            "components": {
                "ai_extractor": {"status": "healthy"},
                "validation_engine": {"status": "healthy"}
            }
        })
        mock_instance.get_service_statistics = Mock(return_value={
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "success_rate": 0.0,
            "average_processing_time": 0.0
        })
        mock_instance.reset_statistics = Mock()
        mock_instance.refresh_vessel_registry = Mock()
        mock_class.return_value = mock_instance
        yield mock_instance


# AI Response Mock Fixtures

@pytest.fixture
def mock_ai_response_complete():
    """Mock complete AI response."""
    response = Mock()
    response.text = json.dumps({
        "policy_number": "POL-2024-001",
        "vessel_name": "Ocean Explorer",
        "policy_start_date": "2024-01-01",
        "policy_end_date": "2024-12-31",
        "insured_value": 1500000.0
    })
    response.usage_metadata = Mock()
    response.usage_metadata.prompt_token_count = 150
    response.usage_metadata.candidates_token_count = 75
    response.usage_metadata.total_token_count = 225
    return response


@pytest.fixture
def mock_ai_response_partial():
    """Mock partial AI response."""
    response = Mock()
    response.text = json.dumps({
        "policy_number": "POL-2024-002",
        "vessel_name": None,
        "policy_start_date": "2024-01-01",
        "policy_end_date": None,
        "insured_value": None
    })
    response.usage_metadata = Mock()
    response.usage_metadata.prompt_token_count = 100
    response.usage_metadata.candidates_token_count = 50
    response.usage_metadata.total_token_count = 150
    return response


@pytest.fixture
def mock_ai_response_invalid_json():
    """Mock AI response with invalid JSON."""
    response = Mock()
    response.text = "This is not valid JSON content"
    return response


@pytest.fixture
def mock_ai_response_empty():
    """Mock empty AI response."""
    response = Mock()
    response.text = ""
    return response


# Test Utility Fixtures

@pytest.fixture
def assert_validation_result():
    """Utility function to assert validation result properties."""
    def _assert_validation_result(result: ValidationResult, expected_rule: str, expected_status: str):
        """
        Assert that a validation result has expected properties.
        
        Args:
            result: ValidationResult to check
            expected_rule: Expected rule name
            expected_status: Expected status (PASS or FAIL)
        """
        assert result.rule == expected_rule
        assert result.status == expected_status
        assert isinstance(result.message, str)
        assert len(result.message) > 0
    
    return _assert_validation_result


@pytest.fixture
def assert_extracted_data():
    """Utility function to assert extracted data properties."""
    def _assert_extracted_data(
        data: ExtractedData,
        policy_number: str = None,
        vessel_name: str = None,
        policy_start_date: str = None,
        policy_end_date: str = None,
        insured_value: float = None
    ):
        """
        Assert that extracted data has expected values.
        
        Args:
            data: ExtractedData to check
            **kwargs: Expected field values (None means don't check)
        """
        if policy_number is not None:
            assert data.policy_number == policy_number
        if vessel_name is not None:
            assert data.vessel_name == vessel_name
        if policy_start_date is not None:
            assert data.policy_start_date == policy_start_date
        if policy_end_date is not None:
            assert data.policy_end_date == policy_end_date
        if insured_value is not None:
            assert data.insured_value == insured_value
    
    return _assert_extracted_data


@pytest.fixture
def create_test_extracted_data():
    """Factory function to create ExtractedData for testing."""
    def _create_test_extracted_data(**kwargs):
        """
        Create ExtractedData with default or specified values.
        
        Args:
            **kwargs: Field values to override defaults
            
        Returns:
            ExtractedData instance
        """
        defaults = {
            "policy_number": "TEST-POL-001",
            "vessel_name": "Test Vessel",
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31",
            "insured_value": 1000000.0
        }
        defaults.update(kwargs)
        return ExtractedData(**defaults)
    
    return _create_test_extracted_data


@pytest.fixture
def create_test_validation_result():
    """Factory function to create ValidationResult for testing."""
    def _create_test_validation_result(rule: str, status: str, message: str = None):
        """
        Create ValidationResult with specified values.
        
        Args:
            rule: Rule name
            status: PASS or FAIL
            message: Optional custom message
            
        Returns:
            ValidationResult instance
        """
        if message is None:
            message = f"Test {status.lower()} message for {rule}"
        
        return ValidationResult(
            rule=rule,
            status=status,
            message=message
        )
    
    return _create_test_validation_result


# Performance Testing Fixtures

@pytest.fixture
def performance_timer():
    """Timer utility for performance testing."""
    import time
    
    class Timer:
        def __init__(self):
            self.start_time = None
            self.end_time = None
        
        def start(self):
            self.start_time = time.time()
        
        def stop(self):
            self.end_time = time.time()
        
        @property
        def elapsed(self):
            if self.start_time is None or self.end_time is None:
                return None
            return self.end_time - self.start_time
        
        def assert_under(self, max_seconds: float):
            assert self.elapsed is not None, "Timer not started/stopped"
            assert self.elapsed < max_seconds, f"Operation took {self.elapsed:.3f}s, expected under {max_seconds}s"
    
    return Timer()


# Database/File System Mock Fixtures

@pytest.fixture
def mock_file_system():
    """Mock file system operations for testing."""
    with patch('builtins.open', mock_open()) as mock_file:
        with patch('pathlib.Path.exists') as mock_exists:
            with patch('pathlib.Path.write_text') as mock_write:
                mock_exists.return_value = True
                yield {
                    'open': mock_file,
                    'exists': mock_exists,
                    'write_text': mock_write
                }


# Error Simulation Fixtures

@pytest.fixture
def simulate_ai_api_error():
    """Fixture to simulate AI API errors."""
    def _simulate_error(error_type: str = "api_error", message: str = "Simulated error"):
        """
        Create appropriate exception for testing error handling.
        
        Args:
            error_type: Type of error to simulate
            message: Error message
            
        Returns:
            Exception instance
        """
        from app.ai_extractor import AIAPIError, AIResponseError, AICircuitBreakerError
        
        error_map = {
            "api_error": AIAPIError,
            "response_error": AIResponseError,
            "circuit_breaker": AICircuitBreakerError,
            "timeout": TimeoutError,
            "generic": Exception
        }
        
        error_class = error_map.get(error_type, Exception)
        return error_class(message)
    
    return _simulate_error


# Test Data Validation Fixtures

@pytest.fixture
def validate_test_data():
    """Utility to validate test data consistency."""
    def _validate_response_structure(response_data: Dict[str, Any]):
        """
        Validate that response data has correct structure.
        
        Args:
            response_data: Response dictionary to validate
        """
        # Check top-level structure
        assert "extracted_data" in response_data
        assert "validation_results" in response_data
        
        # Check extracted_data structure
        extracted = response_data["extracted_data"]
        expected_fields = {
            "policy_number", "vessel_name", "policy_start_date",
            "policy_end_date", "insured_value"
        }
        assert set(extracted.keys()) == expected_fields
        
        # Check validation_results structure
        results = response_data["validation_results"]
        assert isinstance(results, list)
        assert len(results) > 0
        
        for result in results:
            assert "rule" in result
            assert "status" in result
            assert "message" in result
            assert result["status"] in ["PASS", "FAIL"]
    
    return _validate_response_structure


# Cleanup Fixtures

@pytest.fixture(autouse=True)
def cleanup_after_test():
    """Automatic cleanup after each test."""
    yield
    
    # Reset any global state if needed
    # Clear caches, reset singletons, etc.
    pass


# Pytest Configuration Hooks

def pytest_configure(config):
    """Configure pytest with custom markers and settings."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
    config.addinivalue_line(
        "markers", "unit: marks tests as unit tests"
    )
    config.addinivalue_line(
        "markers", "api: marks tests as API tests"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically."""
    for item in items:
        # Add markers based on test file names
        if "test_api" in item.nodeid:
            item.add_marker(pytest.mark.api)
            item.add_marker(pytest.mark.integration)
        elif "test_integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.unit)
        
        # Mark async tests
        if "async" in item.name or item.get_closest_marker("asyncio"):
            item.add_marker(pytest.mark.asyncio)


# Test Session Fixtures

@pytest.fixture(scope="session")
def test_session_stats():
    """Track test session statistics."""
    stats = {
        "tests_run": 0,
        "tests_passed": 0,
        "tests_failed": 0,
        "start_time": None,
        "end_time": None
    }
    
    import time
    stats["start_time"] = time.time()
    
    yield stats
    
    stats["end_time"] = time.time()
    
    # Print session summary
    duration = stats["end_time"] - stats["start_time"]
    print(f"\nTest Session Summary:")
    print(f"Duration: {duration:.2f} seconds")
    print(f"Tests run: {stats['tests_run']}")
    print(f"Passed: {stats['tests_passed']}")
    print(f"Failed: {stats['tests_failed']}")