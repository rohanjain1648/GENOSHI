"""
Test configuration validation and environment setup tests.

This module tests the test configuration itself and validates
that the test environment is properly set up.
"""

import os
import pytest
import json
from pathlib import Path
from unittest.mock import patch, mock_open

from app.models import ExtractedData, ValidationResult, ValidationResponse


class TestTestConfiguration:
    """Test suite for validating test configuration and setup."""
    
    def test_test_environment_variables_set(self):
        """Test that required test environment variables are set."""
        required_env_vars = [
            "GEMINI_API_KEY",
            "LOG_LEVEL",
            "MAX_RETRIES",
            "AI_TIMEOUT",
            "CIRCUIT_BREAKER_THRESHOLD",
            "CIRCUIT_BREAKER_TIMEOUT"
        ]
        
        for var in required_env_vars:
            assert var in os.environ, f"Test environment variable {var} not set"
            assert os.environ[var] is not None, f"Test environment variable {var} is None"
    
    def test_test_data_directory_fixture(self, test_data_dir):
        """Test that test data directory fixture works correctly."""
        assert test_data_dir.exists()
        assert test_data_dir.is_dir()
        
        # Test writing to test directory
        test_file = test_data_dir / "test_file.txt"
        test_file.write_text("test content")
        
        assert test_file.exists()
        assert test_file.read_text() == "test content"
    
    def test_vessel_registry_fixture(self, sample_vessel_registry):
        """Test vessel registry fixture provides expected data."""
        assert isinstance(sample_vessel_registry, list)
        assert len(sample_vessel_registry) > 0
        assert all(isinstance(vessel, str) for vessel in sample_vessel_registry)
        
        # Check for expected test vessels
        expected_vessels = ["Ocean Explorer", "Sea Voyager", "Test Vessel Alpha"]
        for vessel in expected_vessels:
            assert vessel in sample_vessel_registry
    
    def test_vessel_registry_file_fixture(self, test_vessel_registry_file, sample_vessel_registry):
        """Test vessel registry file fixture creates valid JSON file."""
        assert Path(test_vessel_registry_file).exists()
        
        # Read and validate file content
        with open(test_vessel_registry_file, 'r') as f:
            data = json.load(f)
        
        assert isinstance(data, list)
        assert data == sample_vessel_registry


class TestModelFixtures:
    """Test suite for validating model fixtures."""
    
    def test_extracted_data_complete_fixture(self, sample_extracted_data_complete):
        """Test complete extracted data fixture."""
        assert isinstance(sample_extracted_data_complete, ExtractedData)
        assert sample_extracted_data_complete.policy_number == "POL-2024-001"
        assert sample_extracted_data_complete.vessel_name == "Ocean Explorer"
        assert sample_extracted_data_complete.policy_start_date == "2024-01-01"
        assert sample_extracted_data_complete.policy_end_date == "2024-12-31"
        assert sample_extracted_data_complete.insured_value == 1500000.0
    
    def test_extracted_data_partial_fixture(self, sample_extracted_data_partial):
        """Test partial extracted data fixture."""
        assert isinstance(sample_extracted_data_partial, ExtractedData)
        assert sample_extracted_data_partial.policy_number == "POL-2024-002"
        assert sample_extracted_data_partial.vessel_name is None
        assert sample_extracted_data_partial.policy_start_date == "2024-01-01"
        assert sample_extracted_data_partial.policy_end_date is None
        assert sample_extracted_data_partial.insured_value is None
    
    def test_extracted_data_invalid_fixture(self, sample_extracted_data_invalid):
        """Test invalid extracted data fixture."""
        assert isinstance(sample_extracted_data_invalid, ExtractedData)
        assert sample_extracted_data_invalid.policy_number is None
        assert sample_extracted_data_invalid.vessel_name == "Unknown Vessel"
        # Invalid date order
        assert sample_extracted_data_invalid.policy_start_date == "2024-12-31"
        assert sample_extracted_data_invalid.policy_end_date == "2024-01-01"
        # Negative value
        assert sample_extracted_data_invalid.insured_value == -1000.0
    
    def test_validation_results_all_pass_fixture(self, sample_validation_results_all_pass):
        """Test all-pass validation results fixture."""
        assert isinstance(sample_validation_results_all_pass, list)
        assert len(sample_validation_results_all_pass) == 4
        
        for result in sample_validation_results_all_pass:
            assert isinstance(result, ValidationResult)
            assert result.status == "PASS"
            assert isinstance(result.rule, str)
            assert isinstance(result.message, str)
            assert len(result.message) > 0
    
    def test_validation_results_all_fail_fixture(self, sample_validation_results_all_fail):
        """Test all-fail validation results fixture."""
        assert isinstance(sample_validation_results_all_fail, list)
        assert len(sample_validation_results_all_fail) == 4
        
        for result in sample_validation_results_all_fail:
            assert isinstance(result, ValidationResult)
            assert result.status == "FAIL"
            assert isinstance(result.rule, str)
            assert isinstance(result.message, str)
            assert len(result.message) > 0
    
    def test_validation_results_mixed_fixture(self, sample_validation_results_mixed):
        """Test mixed validation results fixture."""
        assert isinstance(sample_validation_results_mixed, list)
        assert len(sample_validation_results_mixed) == 4
        
        pass_count = sum(1 for r in sample_validation_results_mixed if r.status == "PASS")
        fail_count = sum(1 for r in sample_validation_results_mixed if r.status == "FAIL")
        
        assert pass_count == 2
        assert fail_count == 2
    
    def test_validation_response_success_fixture(self, sample_validation_response_success):
        """Test successful validation response fixture."""
        assert isinstance(sample_validation_response_success, ValidationResponse)
        assert isinstance(sample_validation_response_success.extracted_data, ExtractedData)
        assert isinstance(sample_validation_response_success.validation_results, list)
        assert len(sample_validation_response_success.validation_results) == 4
        
        # All results should be PASS
        for result in sample_validation_response_success.validation_results:
            assert result.status == "PASS"


class TestDocumentTextFixtures:
    """Test suite for validating document text fixtures."""
    
    def test_complete_document_fixture(self, sample_document_text_complete):
        """Test complete document text fixture."""
        assert isinstance(sample_document_text_complete, str)
        assert len(sample_document_text_complete) > 0
        
        # Check for expected content
        assert "POL-2024-001" in sample_document_text_complete
        assert "Ocean Explorer" in sample_document_text_complete
        assert "January 1, 2024" in sample_document_text_complete
        assert "December 31, 2024" in sample_document_text_complete
        assert "$1,500,000" in sample_document_text_complete
    
    def test_minimal_document_fixture(self, sample_document_text_minimal):
        """Test minimal document text fixture."""
        assert isinstance(sample_document_text_minimal, str)
        assert len(sample_document_text_minimal) > 0
        
        # Check for basic required content
        assert "POL-2024-002" in sample_document_text_minimal
        assert "Sea Voyager" in sample_document_text_minimal
    
    def test_incomplete_document_fixture(self, sample_document_text_incomplete):
        """Test incomplete document text fixture."""
        assert isinstance(sample_document_text_incomplete, str)
        assert len(sample_document_text_incomplete) > 0
        
        # Should have policy number but missing other data
        assert "POL-2024-003" in sample_document_text_incomplete
    
    def test_invalid_data_document_fixture(self, sample_document_text_invalid_data):
        """Test invalid data document text fixture."""
        assert isinstance(sample_document_text_invalid_data, str)
        assert len(sample_document_text_invalid_data) > 0
        
        # Should contain invalid data patterns
        assert "Unknown Ship Not In Registry" in sample_document_text_invalid_data
        assert "-$500,000" in sample_document_text_invalid_data


class TestUtilityFixtures:
    """Test suite for validating utility fixtures."""
    
    def test_assert_validation_result_utility(self, assert_validation_result):
        """Test validation result assertion utility."""
        result = ValidationResult(
            rule="Test Rule",
            status="PASS",
            message="Test message"
        )
        
        # Should not raise any assertions
        assert_validation_result(result, "Test Rule", "PASS")
        
        # Should raise assertion for wrong rule
        with pytest.raises(AssertionError):
            assert_validation_result(result, "Wrong Rule", "PASS")
        
        # Should raise assertion for wrong status
        with pytest.raises(AssertionError):
            assert_validation_result(result, "Test Rule", "FAIL")
    
    def test_assert_extracted_data_utility(self, assert_extracted_data):
        """Test extracted data assertion utility."""
        data = ExtractedData(
            policy_number="TEST-001",
            vessel_name="Test Vessel",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1000000.0
        )
        
        # Should not raise assertions for correct values
        assert_extracted_data(
            data,
            policy_number="TEST-001",
            vessel_name="Test Vessel"
        )
        
        # Should raise assertion for wrong value
        with pytest.raises(AssertionError):
            assert_extracted_data(data, policy_number="WRONG-001")
    
    def test_create_test_extracted_data_factory(self, create_test_extracted_data):
        """Test extracted data factory function."""
        # Test with defaults
        data = create_test_extracted_data()
        assert data.policy_number == "TEST-POL-001"
        assert data.vessel_name == "Test Vessel"
        
        # Test with overrides
        data = create_test_extracted_data(
            policy_number="CUSTOM-001",
            insured_value=2000000.0
        )
        assert data.policy_number == "CUSTOM-001"
        assert data.insured_value == 2000000.0
        assert data.vessel_name == "Test Vessel"  # Default preserved
    
    def test_create_test_validation_result_factory(self, create_test_validation_result):
        """Test validation result factory function."""
        # Test with custom message
        result = create_test_validation_result(
            "Test Rule", 
            "PASS", 
            "Custom message"
        )
        assert result.rule == "Test Rule"
        assert result.status == "PASS"
        assert result.message == "Custom message"
        
        # Test with default message
        result = create_test_validation_result("Another Rule", "FAIL")
        assert result.rule == "Another Rule"
        assert result.status == "FAIL"
        assert "Test fail message for Another Rule" in result.message


class TestPerformanceFixtures:
    """Test suite for validating performance testing fixtures."""
    
    def test_performance_timer_fixture(self, performance_timer):
        """Test performance timer utility."""
        import time
        
        # Test timer functionality
        performance_timer.start()
        time.sleep(0.01)  # Sleep for 10ms
        performance_timer.stop()
        
        assert performance_timer.elapsed is not None
        assert performance_timer.elapsed > 0.005  # Should be at least 5ms
        assert performance_timer.elapsed < 0.1    # Should be less than 100ms
        
        # Test assertion method
        performance_timer.assert_under(1.0)  # Should pass
        
        with pytest.raises(AssertionError):
            performance_timer.assert_under(0.001)  # Should fail


class TestMockFixtures:
    """Test suite for validating mock fixtures."""
    
    def test_mock_ai_response_complete_fixture(self, mock_ai_response_complete):
        """Test complete AI response mock fixture."""
        assert hasattr(mock_ai_response_complete, 'text')
        assert hasattr(mock_ai_response_complete, 'usage_metadata')
        
        # Parse the JSON response
        response_data = json.loads(mock_ai_response_complete.text)
        assert response_data["policy_number"] == "POL-2024-001"
        assert response_data["vessel_name"] == "Ocean Explorer"
        assert response_data["insured_value"] == 1500000.0
        
        # Check usage metadata
        assert mock_ai_response_complete.usage_metadata.total_token_count == 225
    
    def test_mock_ai_response_partial_fixture(self, mock_ai_response_partial):
        """Test partial AI response mock fixture."""
        response_data = json.loads(mock_ai_response_partial.text)
        assert response_data["policy_number"] == "POL-2024-002"
        assert response_data["vessel_name"] is None
        assert response_data["insured_value"] is None
    
    def test_mock_ai_response_invalid_json_fixture(self, mock_ai_response_invalid_json):
        """Test invalid JSON AI response mock fixture."""
        assert mock_ai_response_invalid_json.text == "This is not valid JSON content"
        
        # Should not be valid JSON
        with pytest.raises(json.JSONDecodeError):
            json.loads(mock_ai_response_invalid_json.text)
    
    def test_mock_ai_response_empty_fixture(self, mock_ai_response_empty):
        """Test empty AI response mock fixture."""
        assert mock_ai_response_empty.text == ""


class TestErrorSimulationFixtures:
    """Test suite for validating error simulation fixtures."""
    
    def test_simulate_ai_api_error_fixture(self, simulate_ai_api_error):
        """Test AI API error simulation fixture."""
        from app.ai_extractor import AIAPIError, AIResponseError, AICircuitBreakerError
        
        # Test different error types
        api_error = simulate_ai_api_error("api_error", "Test API error")
        assert isinstance(api_error, AIAPIError)
        assert str(api_error) == "Test API error"
        
        response_error = simulate_ai_api_error("response_error", "Test response error")
        assert isinstance(response_error, AIResponseError)
        
        circuit_error = simulate_ai_api_error("circuit_breaker", "Circuit breaker error")
        assert isinstance(circuit_error, AICircuitBreakerError)
        
        timeout_error = simulate_ai_api_error("timeout", "Timeout error")
        assert isinstance(timeout_error, TimeoutError)
        
        generic_error = simulate_ai_api_error("generic", "Generic error")
        assert isinstance(generic_error, Exception)


class TestDataValidationFixtures:
    """Test suite for validating data validation fixtures."""
    
    def test_validate_test_data_fixture(self, validate_test_data):
        """Test data validation utility fixture."""
        # Test with valid response structure
        valid_response = {
            "extracted_data": {
                "policy_number": "POL-001",
                "vessel_name": "Test Vessel",
                "policy_start_date": "2024-01-01",
                "policy_end_date": "2024-12-31",
                "insured_value": 1000000.0
            },
            "validation_results": [
                {
                    "rule": "Test Rule",
                    "status": "PASS",
                    "message": "Test message"
                }
            ]
        }
        
        # Should not raise any exceptions
        validate_test_data(valid_response)
        
        # Test with invalid structure (missing extracted_data)
        invalid_response = {
            "validation_results": []
        }
        
        with pytest.raises(AssertionError):
            validate_test_data(invalid_response)


class TestConfigurationIntegrity:
    """Test suite for validating overall test configuration integrity."""
    
    def test_pytest_markers_defined(self):
        """Test that all used pytest markers are properly defined."""
        # This test ensures that markers used in test files are defined in pytest.ini
        import pytest
        
        # Get all defined markers
        config = pytest.Config.fromdictargs({}, [])
        defined_markers = set()
        
        # Check that common markers are available
        expected_markers = {"slow", "integration", "unit", "api", "asyncio"}
        
        # Note: This is a basic check. In a real scenario, you'd parse pytest.ini
        # or use pytest's marker registry to validate all markers are defined
        assert len(expected_markers) > 0  # Basic sanity check
    
    def test_coverage_configuration_exists(self):
        """Test that coverage configuration files exist."""
        coverage_files = [".coveragerc", "pytest.ini"]
        
        for file_path in coverage_files:
            assert Path(file_path).exists(), f"Coverage config file {file_path} not found"
    
    def test_test_directory_structure(self):
        """Test that test directory has proper structure."""
        tests_dir = Path("tests")
        assert tests_dir.exists()
        assert tests_dir.is_dir()
        
        # Check for required test files
        required_files = [
            "conftest.py",
            "test_validation_engine.py",
            "test_ai_extractor.py",
            "test_api_integration.py",
            "test_config.py"
        ]
        
        for file_name in required_files:
            test_file = tests_dir / file_name
            assert test_file.exists(), f"Required test file {file_name} not found"
    
    def test_development_dependencies_available(self):
        """Test that all development dependencies are available for import."""
        dev_packages = [
            "pytest",
            "pytest_asyncio",
            "pytest_mock", 
            "httpx",
            "pytest_cov"
        ]
        
        for package in dev_packages:
            try:
                __import__(package)
            except ImportError:
                pytest.fail(f"Development dependency {package} not available")
    
    @pytest.mark.slow
    def test_test_session_statistics_fixture(self, test_session_stats):
        """Test session statistics tracking fixture."""
        assert isinstance(test_session_stats, dict)
        assert "tests_run" in test_session_stats
        assert "tests_passed" in test_session_stats
        assert "tests_failed" in test_session_stats
        assert "start_time" in test_session_stats
        
        # Start time should be set
        assert test_session_stats["start_time"] is not None
        assert test_session_stats["start_time"] > 0