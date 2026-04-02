"""
Unit tests for Pydantic models.

Tests cover model validation, serialization, field constraints,
and error handling for all data models used in the API.
"""

import pytest
from datetime import datetime
from pydantic import ValidationError

from app.models import (
    DocumentRequest,
    ExtractedData,
    ValidationResult,
    ValidationResponse,
    ErrorResponse
)


class TestDocumentRequest:
    """Test suite for DocumentRequest model."""
    
    def test_document_request_valid(self):
        """Test valid DocumentRequest creation."""
        request = DocumentRequest(document_text="Valid insurance document text")
        
        assert request.document_text == "Valid insurance document text"
    
    def test_document_request_strips_whitespace(self):
        """Test that DocumentRequest strips whitespace."""
        request = DocumentRequest(document_text="  Valid text  ")
        
        assert request.document_text == "Valid text"
    
    def test_document_request_empty_text_fails(self):
        """Test that empty document text fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            DocumentRequest(document_text="")
        
        assert "Document text cannot be empty" in str(exc_info.value)
    
    def test_document_request_whitespace_only_fails(self):
        """Test that whitespace-only text fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            DocumentRequest(document_text="   \n\t   ")
        
        assert "Document text cannot be empty" in str(exc_info.value)
    
    def test_document_request_too_long_fails(self):
        """Test that text exceeding max length fails validation."""
        long_text = "x" * (100000 + 1)  # Exceed 100KB limit
        
        with pytest.raises(ValidationError) as exc_info:
            DocumentRequest(document_text=long_text)
        
        assert "String should have at most" in str(exc_info.value)
    
    def test_document_request_missing_field_fails(self):
        """Test that missing document_text field fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            DocumentRequest()
        
        assert "Field required" in str(exc_info.value)
    
    def test_document_request_extra_fields_forbidden(self):
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError) as exc_info:
            DocumentRequest(
                document_text="Valid text",
                extra_field="not allowed"
            )
        
        assert "Extra inputs are not permitted" in str(exc_info.value)


class TestExtractedData:
    """Test suite for ExtractedData model."""
    
    def test_extracted_data_all_fields_valid(self):
        """Test ExtractedData with all valid fields."""
        data = ExtractedData(
            policy_number="POL-2024-001",
            vessel_name="Ocean Explorer",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1500000.0
        )
        
        assert data.policy_number == "POL-2024-001"
        assert data.vessel_name == "Ocean Explorer"
        assert data.policy_start_date == "2024-01-01"
        assert data.policy_end_date == "2024-12-31"
        assert data.insured_value == 1500000.0
    
    def test_extracted_data_all_fields_none(self):
        """Test ExtractedData with all fields as None."""
        data = ExtractedData()
        
        assert data.policy_number is None
        assert data.vessel_name is None
        assert data.policy_start_date is None
        assert data.policy_end_date is None
        assert data.insured_value is None
    
    def test_extracted_data_strips_whitespace(self):
        """Test that ExtractedData strips whitespace from string fields."""
        data = ExtractedData(
            policy_number="  POL-001  ",
            vessel_name="  Ocean Explorer  "
        )
        
        assert data.policy_number == "POL-001"
        assert data.vessel_name == "Ocean Explorer"
    
    def test_extracted_data_empty_strings_become_none(self):
        """Test that empty strings become None."""
        data = ExtractedData(
            policy_number="",
            vessel_name="   ",  # Whitespace only
            policy_start_date="",
            policy_end_date="   "
        )
        
        assert data.policy_number is None
        assert data.vessel_name is None
        assert data.policy_start_date is None
        assert data.policy_end_date is None
    
    def test_extracted_data_valid_dates(self):
        """Test ExtractedData with valid ISO dates."""
        data = ExtractedData(
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31"
        )
        
        assert data.policy_start_date == "2024-01-01"
        assert data.policy_end_date == "2024-12-31"
    
    def test_extracted_data_invalid_date_format_fails(self):
        """Test that invalid date format fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedData(policy_start_date="01/01/2024")  # Wrong format
        
        assert "Date must be in ISO format" in str(exc_info.value)
    
    def test_extracted_data_invalid_date_value_fails(self):
        """Test that invalid date value fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedData(policy_start_date="2024-13-01")  # Invalid month
        
        assert "Invalid date" in str(exc_info.value)
    
    def test_extracted_data_leap_year_date_valid(self):
        """Test that leap year date is valid."""
        data = ExtractedData(policy_start_date="2024-02-29")  # 2024 is leap year
        
        assert data.policy_start_date == "2024-02-29"
    
    def test_extracted_data_non_leap_year_date_fails(self):
        """Test that Feb 29 on non-leap year fails."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedData(policy_start_date="2023-02-29")  # 2023 is not leap year
        
        assert "Invalid date" in str(exc_info.value)
    
    def test_extracted_data_positive_insured_value(self):
        """Test ExtractedData with positive insured value."""
        data = ExtractedData(insured_value=1500000.0)
        
        assert data.insured_value == 1500000.0
    
    def test_extracted_data_zero_insured_value(self):
        """Test ExtractedData with zero insured value."""
        data = ExtractedData(insured_value=0.0)
        
        assert data.insured_value == 0.0
    
    def test_extracted_data_negative_insured_value_fails(self):
        """Test that negative insured value fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedData(insured_value=-1000.0)
        
        assert "Insured value must be non-negative" in str(exc_info.value)
    
    def test_extracted_data_insured_value_rounding(self):
        """Test that insured value is rounded to 2 decimal places."""
        data = ExtractedData(insured_value=1500000.123456)
        
        assert data.insured_value == 1500000.12
    
    def test_extracted_data_extra_fields_forbidden(self):
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedData(
                policy_number="POL-001",
                extra_field="not allowed"
            )
        
        assert "Extra inputs are not permitted" in str(exc_info.value)


class TestValidationResult:
    """Test suite for ValidationResult model."""
    
    def test_validation_result_valid_pass(self):
        """Test ValidationResult with PASS status."""
        result = ValidationResult(
            rule="Date Consistency",
            status="PASS",
            message="Policy dates are consistent"
        )
        
        assert result.rule == "Date Consistency"
        assert result.status == "PASS"
        assert result.message == "Policy dates are consistent"
    
    def test_validation_result_valid_fail(self):
        """Test ValidationResult with FAIL status."""
        result = ValidationResult(
            rule="Vessel Name",
            status="FAIL",
            message="Vessel not found in registry"
        )
        
        assert result.rule == "Vessel Name"
        assert result.status == "FAIL"
        assert result.message == "Vessel not found in registry"
    
    def test_validation_result_strips_whitespace(self):
        """Test that ValidationResult strips whitespace."""
        result = ValidationResult(
            rule="  Date Consistency  ",
            status="PASS",
            message="  Valid dates  "
        )
        
        assert result.rule == "Date Consistency"
        assert result.message == "Valid dates"
    
    def test_validation_result_invalid_status_fails(self):
        """Test that invalid status fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ValidationResult(
                rule="Test Rule",
                status="INVALID",  # Not PASS or FAIL
                message="Test message"
            )
        
        assert "Input should be 'PASS' or 'FAIL'" in str(exc_info.value)
    
    def test_validation_result_empty_rule_fails(self):
        """Test that empty rule fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ValidationResult(
                rule="",
                status="PASS",
                message="Test message"
            )
        
        assert "Field cannot be empty" in str(exc_info.value)
    
    def test_validation_result_empty_message_fails(self):
        """Test that empty message fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ValidationResult(
                rule="Test Rule",
                status="PASS",
                message=""
            )
        
        assert "Field cannot be empty" in str(exc_info.value)
    
    def test_validation_result_whitespace_only_rule_fails(self):
        """Test that whitespace-only rule fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ValidationResult(
                rule="   ",
                status="PASS",
                message="Test message"
            )
        
        assert "Field cannot be empty" in str(exc_info.value)
    
    def test_validation_result_missing_fields_fail(self):
        """Test that missing required fields fail validation."""
        with pytest.raises(ValidationError) as exc_info:
            ValidationResult()
        
        assert "Field required" in str(exc_info.value)
    
    def test_validation_result_extra_fields_forbidden(self):
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError) as exc_info:
            ValidationResult(
                rule="Test Rule",
                status="PASS",
                message="Test message",
                extra_field="not allowed"
            )
        
        assert "Extra inputs are not permitted" in str(exc_info.value)


class TestValidationResponse:
    """Test suite for ValidationResponse model."""
    
    def test_validation_response_valid(self):
        """Test valid ValidationResponse creation."""
        extracted_data = ExtractedData(
            policy_number="POL-001",
            vessel_name="Test Vessel"
        )
        
        validation_results = [
            ValidationResult(
                rule="Test Rule",
                status="PASS",
                message="Test passed"
            )
        ]
        
        response = ValidationResponse(
            extracted_data=extracted_data,
            validation_results=validation_results
        )
        
        assert response.extracted_data == extracted_data
        assert response.validation_results == validation_results
        assert len(response.validation_results) == 1
    
    def test_validation_response_multiple_results(self):
        """Test ValidationResponse with multiple validation results."""
        extracted_data = ExtractedData()
        
        validation_results = [
            ValidationResult(rule="Rule 1", status="PASS", message="Pass 1"),
            ValidationResult(rule="Rule 2", status="FAIL", message="Fail 1"),
            ValidationResult(rule="Rule 3", status="PASS", message="Pass 2")
        ]
        
        response = ValidationResponse(
            extracted_data=extracted_data,
            validation_results=validation_results
        )
        
        assert len(response.validation_results) == 3
        assert response.validation_results[0].status == "PASS"
        assert response.validation_results[1].status == "FAIL"
        assert response.validation_results[2].status == "PASS"
    
    def test_validation_response_empty_results_fails(self):
        """Test that empty validation results fail validation."""
        extracted_data = ExtractedData()
        
        with pytest.raises(ValidationError) as exc_info:
            ValidationResponse(
                extracted_data=extracted_data,
                validation_results=[]
            )
        
        assert "Validation results cannot be empty" in str(exc_info.value)
    
    def test_validation_response_missing_extracted_data_fails(self):
        """Test that missing extracted_data fails validation."""
        validation_results = [
            ValidationResult(rule="Test", status="PASS", message="Test")
        ]
        
        with pytest.raises(ValidationError) as exc_info:
            ValidationResponse(validation_results=validation_results)
        
        assert "Field required" in str(exc_info.value)
    
    def test_validation_response_missing_results_fails(self):
        """Test that missing validation_results fails validation."""
        extracted_data = ExtractedData()
        
        with pytest.raises(ValidationError) as exc_info:
            ValidationResponse(extracted_data=extracted_data)
        
        assert "Field required" in str(exc_info.value)
    
    def test_validation_response_extra_fields_forbidden(self):
        """Test that extra fields are forbidden."""
        extracted_data = ExtractedData()
        validation_results = [
            ValidationResult(rule="Test", status="PASS", message="Test")
        ]
        
        with pytest.raises(ValidationError) as exc_info:
            ValidationResponse(
                extracted_data=extracted_data,
                validation_results=validation_results,
                extra_field="not allowed"
            )
        
        assert "Extra inputs are not permitted" in str(exc_info.value)


class TestErrorResponse:
    """Test suite for ErrorResponse model."""
    
    def test_error_response_valid(self):
        """Test valid ErrorResponse creation."""
        response = ErrorResponse(
            error="ValidationError",
            detail="Invalid input provided"
        )
        
        assert response.error == "ValidationError"
        assert response.detail == "Invalid input provided"
        assert isinstance(response.timestamp, datetime)
    
    def test_error_response_custom_timestamp(self):
        """Test ErrorResponse with custom timestamp."""
        custom_time = datetime(2024, 1, 1, 12, 0, 0)
        
        response = ErrorResponse(
            error="TestError",
            detail="Test detail",
            timestamp=custom_time
        )
        
        assert response.timestamp == custom_time
    
    def test_error_response_strips_whitespace(self):
        """Test that ErrorResponse strips whitespace."""
        response = ErrorResponse(
            error="  ValidationError  ",
            detail="  Invalid input  "
        )
        
        assert response.error == "ValidationError"
        assert response.detail == "Invalid input"
    
    def test_error_response_empty_error_fails(self):
        """Test that empty error fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ErrorResponse(
                error="",
                detail="Test detail"
            )
        
        assert "Error fields cannot be empty" in str(exc_info.value)
    
    def test_error_response_empty_detail_fails(self):
        """Test that empty detail fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ErrorResponse(
                error="TestError",
                detail=""
            )
        
        assert "Error fields cannot be empty" in str(exc_info.value)
    
    def test_error_response_whitespace_only_error_fails(self):
        """Test that whitespace-only error fails validation."""
        with pytest.raises(ValidationError) as exc_info:
            ErrorResponse(
                error="   ",
                detail="Test detail"
            )
        
        assert "Error fields cannot be empty" in str(exc_info.value)
    
    def test_error_response_missing_fields_fail(self):
        """Test that missing required fields fail validation."""
        with pytest.raises(ValidationError) as exc_info:
            ErrorResponse()
        
        assert "Field required" in str(exc_info.value)
    
    def test_error_response_extra_fields_forbidden(self):
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError) as exc_info:
            ErrorResponse(
                error="TestError",
                detail="Test detail",
                extra_field="not allowed"
            )
        
        assert "Extra inputs are not permitted" in str(exc_info.value)


class TestModelSerialization:
    """Test suite for model serialization and deserialization."""
    
    def test_extracted_data_serialization(self):
        """Test ExtractedData JSON serialization."""
        data = ExtractedData(
            policy_number="POL-001",
            vessel_name="Test Vessel",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1000000.0
        )
        
        json_data = data.model_dump()
        
        assert json_data["policy_number"] == "POL-001"
        assert json_data["vessel_name"] == "Test Vessel"
        assert json_data["policy_start_date"] == "2024-01-01"
        assert json_data["policy_end_date"] == "2024-12-31"
        assert json_data["insured_value"] == 1000000.0
    
    def test_validation_response_serialization(self):
        """Test ValidationResponse JSON serialization."""
        extracted_data = ExtractedData(policy_number="POL-001")
        validation_results = [
            ValidationResult(rule="Test", status="PASS", message="OK")
        ]
        
        response = ValidationResponse(
            extracted_data=extracted_data,
            validation_results=validation_results
        )
        
        json_data = response.model_dump()
        
        assert "extracted_data" in json_data
        assert "validation_results" in json_data
        assert json_data["extracted_data"]["policy_number"] == "POL-001"
        assert len(json_data["validation_results"]) == 1
        assert json_data["validation_results"][0]["rule"] == "Test"
    
    def test_error_response_serialization(self):
        """Test ErrorResponse JSON serialization."""
        response = ErrorResponse(
            error="TestError",
            detail="Test detail"
        )
        
        json_data = response.model_dump()
        
        assert json_data["error"] == "TestError"
        assert json_data["detail"] == "Test detail"
        assert "timestamp" in json_data
    
    def test_model_deserialization_from_dict(self):
        """Test model creation from dictionary."""
        data_dict = {
            "policy_number": "POL-001",
            "vessel_name": "Test Vessel",
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31",
            "insured_value": 1000000.0
        }
        
        data = ExtractedData(**data_dict)
        
        assert data.policy_number == "POL-001"
        assert data.vessel_name == "Test Vessel"
        assert data.insured_value == 1000000.0


class TestModelEdgeCases:
    """Test suite for model edge cases and boundary conditions."""
    
    def test_extracted_data_very_large_insured_value(self):
        """Test ExtractedData with very large insured value."""
        large_value = 999999999999.99
        data = ExtractedData(insured_value=large_value)
        
        assert data.insured_value == large_value
    
    def test_extracted_data_very_small_insured_value(self):
        """Test ExtractedData with very small positive insured value."""
        small_value = 0.01
        data = ExtractedData(insured_value=small_value)
        
        assert data.insured_value == small_value
    
    def test_validation_result_very_long_message(self):
        """Test ValidationResult with very long message."""
        long_message = "x" * 1000
        result = ValidationResult(
            rule="Test Rule",
            status="PASS",
            message=long_message
        )
        
        assert result.message == long_message
    
    def test_document_request_max_length_boundary(self):
        """Test DocumentRequest at max length boundary."""
        max_text = "x" * 100000  # Exactly 100KB
        request = DocumentRequest(document_text=max_text)
        
        assert len(request.document_text) == 100000
    
    def test_extracted_data_unicode_characters(self):
        """Test ExtractedData with unicode characters."""
        data = ExtractedData(
            policy_number="POL-2024-测试",
            vessel_name="Ocean Explorer 🚢"
        )
        
        assert data.policy_number == "POL-2024-测试"
        assert data.vessel_name == "Ocean Explorer 🚢"
    
    def test_validation_result_special_characters(self):
        """Test ValidationResult with special characters."""
        result = ValidationResult(
            rule="Special Characters & Symbols",
            status="PASS",
            message="Test with symbols: @#$%^&*()_+-=[]{}|;':\",./<>?"
        )
        
        assert "Special Characters & Symbols" in result.rule
        assert "@#$%^&*" in result.message