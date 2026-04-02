"""
Additional test fixtures and utilities for comprehensive testing.

This module provides specialized fixtures and utilities that complement
the main conftest.py fixtures for specific testing scenarios.
"""

import pytest
import json
import tempfile
from pathlib import Path
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock

from app.models import ExtractedData, ValidationResult, ValidationResponse


@pytest.fixture
def sample_documents():
    """Collection of sample insurance documents for testing."""
    return {
        "complete_valid": """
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
        """,
        
        "minimal_valid": """
            Policy: POL-2024-002
            Vessel: Sea Voyager
            Period: 2024-01-01 to 2024-12-31
            Value: $750,000
        """,
        
        "incomplete_data": """
            MARINE INSURANCE DOCUMENT
            
            Policy Number: POL-2024-003
            
            Some vessel information is missing.
            Coverage details are not specified.
        """,
        
        "invalid_data": """
            MARINE INSURANCE POLICY
            
            Policy Number: 
            Vessel Name: Unknown Ship Not In Registry
            Policy Period: From December 31, 2024 to January 1, 2024
            Sum Insured: -$500,000.00
            
            This document contains invalid data for testing.
        """,
        
        "edge_case_formatting": """
            *** MARINE INSURANCE ***
            
            POL#: POL-2024-004
            VESSEL: "Maritime Princess"
            START: 01/01/2024
            END: 31/12/2024
            COVERAGE: 2,500,000.00 USD
            
            Special formatting test case.
        """,
        
        "large_document": """
            COMPREHENSIVE MARINE INSURANCE POLICY DOCUMENT
            
            Policy Number: POL-2024-LARGE-001
            Vessel Name: Deep Water Navigator
            
            DETAILED POLICY INFORMATION:
            Policy Start Date: January 1, 2024
            Policy End Date: December 31, 2024
            Sum Insured: $5,000,000.00
            
            COVERAGE DETAILS:
            - Hull and Machinery Coverage
            - Protection and Indemnity
            - Cargo Coverage
            - War Risks Coverage
            
            VESSEL SPECIFICATIONS:
            Length: 150 meters
            Beam: 25 meters
            Gross Tonnage: 5000 GT
            Year Built: 2020
            Classification Society: Lloyd's Register
            
            NAVIGATION LIMITS:
            Worldwide including inland waters, rivers, and canals
            
            ADDITIONAL CLAUSES:
            This policy includes various additional clauses and conditions
            that provide comprehensive coverage for marine risks.
            
            """ * 10  # Make it larger
    }


@pytest.fixture
def expected_extractions():
    """Expected extraction results for sample documents."""
    return {
        "complete_valid": ExtractedData(
            policy_number="POL-2024-001",
            vessel_name="Ocean Explorer",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1500000.0
        ),
        
        "minimal_valid": ExtractedData(
            policy_number="POL-2024-002",
            vessel_name="Sea Voyager",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=750000.0
        ),
        
        "incomplete_data": ExtractedData(
            policy_number="POL-2024-003",
            vessel_name=None,
            policy_start_date=None,
            policy_end_date=None,
            insured_value=None
        ),
        
        "edge_case_formatting": ExtractedData(
            policy_number="POL-2024-004",
            vessel_name="Maritime Princess",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=2500000.0
        )
    }


@pytest.fixture
def validation_scenarios():
    """Validation scenarios with expected outcomes."""
    return {
        "all_pass": {
            "data": ExtractedData(
                policy_number="POL-2024-001",
                vessel_name="Ocean Explorer",
                policy_start_date="2024-01-01",
                policy_end_date="2024-12-31",
                insured_value=1500000.0
            ),
            "expected_results": [
                {"rule": "Date Consistency", "status": "PASS"},
                {"rule": "Insured Value", "status": "PASS"},
                {"rule": "Vessel Name", "status": "PASS"},
                {"rule": "Completeness Check", "status": "PASS"}
            ]
        },
        
        "all_fail": {
            "data": ExtractedData(
                policy_number=None,
                vessel_name="Unknown Vessel",
                policy_start_date="2024-12-31",
                policy_end_date="2024-01-01",
                insured_value=-1000.0
            ),
            "expected_results": [
                {"rule": "Date Consistency", "status": "FAIL"},
                {"rule": "Insured Value", "status": "FAIL"},
                {"rule": "Vessel Name", "status": "FAIL"},
                {"rule": "Completeness Check", "status": "FAIL"}
            ]
        },
        
        "mixed_results": {
            "data": ExtractedData(
                policy_number="POL-2024-001",
                vessel_name="Unknown Vessel",
                policy_start_date="2024-01-01",
                policy_end_date="2024-12-31",
                insured_value=-500.0
            ),
            "expected_results": [
                {"rule": "Date Consistency", "status": "PASS"},
                {"rule": "Insured Value", "status": "FAIL"},
                {"rule": "Vessel Name", "status": "FAIL"},
                {"rule": "Completeness Check", "status": "PASS"}
            ]
        }
    }


@pytest.fixture
def api_test_cases():
    """API test cases with expected responses."""
    return {
        "valid_request": {
            "request": {"document_text": "Valid insurance document text"},
            "expected_status": 200,
            "expected_fields": ["extracted_data", "validation_results"]
        },
        
        "empty_request": {
            "request": {},
            "expected_status": 422,
            "expected_error": "document_text"
        },
        
        "empty_text": {
            "request": {"document_text": ""},
            "expected_status": 422,
            "expected_error": "empty"
        },
        
        "whitespace_only": {
            "request": {"document_text": "   \n\t   "},
            "expected_status": 422,
            "expected_error": "empty"
        },
        
        "too_large": {
            "request": {"document_text": "x" * (100 * 1024 + 1)},
            "expected_status": 422,
            "expected_error": "max_length"
        }
    }


@pytest.fixture
def mock_ai_responses():
    """Mock AI responses for different scenarios."""
    return {
        "success": {
            "text": json.dumps({
                "policy_number": "POL-2024-001",
                "vessel_name": "Ocean Explorer",
                "policy_start_date": "2024-01-01",
                "policy_end_date": "2024-12-31",
                "insured_value": 1500000.0
            }),
            "usage_metadata": Mock(
                prompt_token_count=150,
                candidates_token_count=75,
                total_token_count=225
            )
        },
        
        "partial": {
            "text": json.dumps({
                "policy_number": "POL-2024-002",
                "vessel_name": None,
                "policy_start_date": "2024-01-01",
                "policy_end_date": None,
                "insured_value": None
            }),
            "usage_metadata": Mock(
                prompt_token_count=100,
                candidates_token_count=50,
                total_token_count=150
            )
        },
        
        "invalid_json": {
            "text": "This is not valid JSON content",
            "usage_metadata": Mock(
                prompt_token_count=80,
                candidates_token_count=20,
                total_token_count=100
            )
        },
        
        "empty": {
            "text": "",
            "usage_metadata": Mock(
                prompt_token_count=50,
                candidates_token_count=0,
                total_token_count=50
            )
        },
        
        "with_markdown": {
            "text": f"""```json
{json.dumps({
    "policy_number": "POL-001",
    "vessel_name": "Test Vessel",
    "policy_start_date": "2024-01-01",
    "policy_end_date": "2024-12-31",
    "insured_value": 1000000.0
})}
```""",
            "usage_metadata": Mock(
                prompt_token_count=120,
                candidates_token_count=60,
                total_token_count=180
            )
        }
    }


@pytest.fixture
def performance_benchmarks():
    """Performance benchmarks for testing."""
    return {
        "api_response_time": 5.0,  # seconds
        "ai_extraction_time": 3.0,  # seconds
        "validation_time": 0.1,  # seconds
        "memory_usage_mb": 100,  # MB
        "concurrent_requests": 10
    }


@pytest.fixture
def error_scenarios():
    """Error scenarios for testing error handling."""
    return {
        "ai_api_error": {
            "exception": Exception("AI API Error"),
            "expected_status": 500,
            "expected_message": "AI extraction failed"
        },
        
        "timeout_error": {
            "exception": TimeoutError("Request timed out"),
            "expected_status": 500,
            "expected_message": "timed out"
        },
        
        "validation_error": {
            "exception": ValueError("Validation failed"),
            "expected_status": 422,
            "expected_message": "Validation failed"
        },
        
        "service_unavailable": {
            "exception": ConnectionError("Service unavailable"),
            "expected_status": 503,
            "expected_message": "Service unavailable"
        }
    }


@pytest.fixture
def test_environment_config():
    """Test environment configuration."""
    return {
        "test_api_key": "test-gemini-api-key-12345",
        "test_timeout": 5.0,
        "test_max_retries": 2,
        "test_circuit_breaker_threshold": 3,
        "test_vessel_registry": [
            "Ocean Explorer",
            "Sea Voyager",
            "Maritime Princess",
            "Blue Horizon",
            "Coastal Guardian",
            "Deep Water Navigator",
            "Test Vessel Alpha",
            "Test Vessel Beta"
        ]
    }


class TestDataFactory:
    """Factory class for creating test data objects."""
    
    @staticmethod
    def create_extracted_data(**overrides):
        """Create ExtractedData with default values and overrides."""
        defaults = {
            "policy_number": "TEST-POL-001",
            "vessel_name": "Test Vessel",
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31",
            "insured_value": 1000000.0
        }
        defaults.update(overrides)
        return ExtractedData(**defaults)
    
    @staticmethod
    def create_validation_result(rule: str, status: str, message: str = None):
        """Create ValidationResult with specified values."""
        if message is None:
            message = f"Test {status.lower()} message for {rule}"
        
        return ValidationResult(
            rule=rule,
            status=status,
            message=message
        )
    
    @staticmethod
    def create_validation_response(extracted_data=None, validation_results=None):
        """Create ValidationResponse with default or specified data."""
        if extracted_data is None:
            extracted_data = TestDataFactory.create_extracted_data()
        
        if validation_results is None:
            validation_results = [
                TestDataFactory.create_validation_result("Test Rule", "PASS")
            ]
        
        return ValidationResponse(
            extracted_data=extracted_data,
            validation_results=validation_results
        )


class TestUtilities:
    """Utility functions for testing."""
    
    @staticmethod
    def assert_validation_result_structure(result: ValidationResult):
        """Assert that validation result has correct structure."""
        assert hasattr(result, 'rule')
        assert hasattr(result, 'status')
        assert hasattr(result, 'message')
        assert result.status in ["PASS", "FAIL"]
        assert isinstance(result.rule, str)
        assert isinstance(result.message, str)
        assert len(result.rule) > 0
        assert len(result.message) > 0
    
    @staticmethod
    def assert_extracted_data_structure(data: ExtractedData):
        """Assert that extracted data has correct structure."""
        assert hasattr(data, 'policy_number')
        assert hasattr(data, 'vessel_name')
        assert hasattr(data, 'policy_start_date')
        assert hasattr(data, 'policy_end_date')
        assert hasattr(data, 'insured_value')
    
    @staticmethod
    def assert_response_structure(response_data: dict):
        """Assert that API response has correct structure."""
        assert "extracted_data" in response_data
        assert "validation_results" in response_data
        
        extracted = response_data["extracted_data"]
        expected_fields = {
            "policy_number", "vessel_name", "policy_start_date",
            "policy_end_date", "insured_value"
        }
        assert set(extracted.keys()) == expected_fields
        
        results = response_data["validation_results"]
        assert isinstance(results, list)
        assert len(results) > 0
        
        for result in results:
            assert "rule" in result
            assert "status" in result
            assert "message" in result
            assert result["status"] in ["PASS", "FAIL"]
    
    @staticmethod
    def create_temp_vessel_registry(vessels: List[str]) -> str:
        """Create temporary vessel registry file for testing."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(vessels, f)
            return f.name
    
    @staticmethod
    def cleanup_temp_file(file_path: str):
        """Clean up temporary file."""
        try:
            Path(file_path).unlink()
        except FileNotFoundError:
            pass


# Export utilities for easy import
__all__ = [
    'TestDataFactory',
    'TestUtilities'
]