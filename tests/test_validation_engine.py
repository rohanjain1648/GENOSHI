"""
Unit tests for the ValidationEngine class.

Tests cover all business rule validation methods, edge cases,
and error handling scenarios with mocked vessel registry.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open
from datetime import datetime

from app.validation import ValidationEngine
from app.models import ExtractedData, ValidationResult


class TestValidationEngine:
    """Test suite for ValidationEngine business rule validation."""
    
    @pytest.fixture
    def mock_vessel_registry(self, tmp_path):
        """Create a temporary vessel registry file for testing."""
        test_vessels = [
            "Ocean Explorer",
            "Sea Voyager", 
            "Maritime Princess",
            "Test Vessel"
        ]
        
        registry_file = tmp_path / "test_vessels.json"
        registry_file.write_text(json.dumps(test_vessels))
        return str(registry_file)
    
    @pytest.fixture
    def validation_engine(self, mock_vessel_registry):
        """Create ValidationEngine instance with test vessel registry."""
        return ValidationEngine(vessel_registry_path=mock_vessel_registry)
    
    @pytest.fixture
    def valid_extracted_data(self):
        """Create valid ExtractedData for testing."""
        return ExtractedData(
            policy_number="POL-2024-001",
            vessel_name="Ocean Explorer",
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31",
            insured_value=1500000.0
        )

    # Date Consistency Validation Tests
    
    def test_validate_date_consistency_pass(self, validation_engine):
        """Test date consistency validation with valid dates."""
        data = ExtractedData(
            policy_start_date="2024-01-01",
            policy_end_date="2024-12-31"
        )
        
        result = validation_engine._validate_date_consistency(data)
        
        assert result.rule == "Date Consistency"
        assert result.status == "PASS"
        assert "2024-12-31" in result.message
        assert "2024-01-01" in result.message
    
    def test_validate_date_consistency_fail_end_before_start(self, validation_engine):
        """Test date consistency validation when end date is before start date."""
        data = ExtractedData(
            policy_start_date="2024-12-31",
            policy_end_date="2024-01-01"
        )
        
        result = validation_engine._validate_date_consistency(data)
        
        assert result.rule == "Date Consistency"
        assert result.status == "FAIL"
        assert "must be after" in result.message
    
    def test_validate_date_consistency_fail_same_dates(self, validation_engine):
        """Test date consistency validation when dates are the same."""
        data = ExtractedData(
            policy_start_date="2024-01-01",
            policy_end_date="2024-01-01"
        )
        
        result = validation_engine._validate_date_consistency(data)
        
        assert result.rule == "Date Consistency"
        assert result.status == "FAIL"
        assert "must be after" in result.message
    
    def test_validate_date_consistency_fail_missing_start_date(self, validation_engine):
        """Test date consistency validation with missing start date."""
        data = ExtractedData(
            policy_start_date=None,
            policy_end_date="2024-12-31"
        )
        
        result = validation_engine._validate_date_consistency(data)
        
        assert result.rule == "Date Consistency"
        assert result.status == "FAIL"
        assert "Both policy start date and end date are required" in result.message
    
    def test_validate_date_consistency_fail_missing_end_date(self, validation_engine):
        """Test date consistency validation with missing end date."""
        data = ExtractedData(
            policy_start_date="2024-01-01",
            policy_end_date=None
        )
        
        result = validation_engine._validate_date_consistency(data)
        
        assert result.rule == "Date Consistency"
        assert result.status == "FAIL"
        assert "Both policy start date and end date are required" in result.message
    
    def test_validate_date_consistency_fail_invalid_date_format(self, validation_engine):
        """Test date consistency validation with invalid date format."""
        data = ExtractedData(
            policy_start_date="invalid-date",
            policy_end_date="2024-12-31"
        )
        
        result = validation_engine._validate_date_consistency(data)
        
        assert result.rule == "Date Consistency"
        assert result.status == "FAIL"
        assert "Invalid date format" in result.message

    # Insured Value Validation Tests
    
    def test_validate_insured_value_pass(self, validation_engine):
        """Test insured value validation with valid positive value."""
        data = ExtractedData(insured_value=1500000.0)
        
        result = validation_engine._validate_insured_value(data)
        
        assert result.rule == "Insured Value"
        assert result.status == "PASS"
        assert "$1,500,000.00" in result.message
    
    def test_validate_insured_value_pass_small_value(self, validation_engine):
        """Test insured value validation with small positive value."""
        data = ExtractedData(insured_value=0.01)
        
        result = validation_engine._validate_insured_value(data)
        
        assert result.rule == "Insured Value"
        assert result.status == "PASS"
        assert "$0.01" in result.message
    
    def test_validate_insured_value_fail_zero(self, validation_engine):
        """Test insured value validation with zero value."""
        data = ExtractedData(insured_value=0.0)
        
        result = validation_engine._validate_insured_value(data)
        
        assert result.rule == "Insured Value"
        assert result.status == "FAIL"
        assert "must be greater than zero" in result.message
    
    def test_validate_insured_value_fail_negative(self, validation_engine):
        """Test insured value validation with negative value."""
        data = ExtractedData(insured_value=-1000.0)
        
        result = validation_engine._validate_insured_value(data)
        
        assert result.rule == "Insured Value"
        assert result.status == "FAIL"
        assert "must be greater than zero" in result.message
    
    def test_validate_insured_value_fail_none(self, validation_engine):
        """Test insured value validation with None value."""
        data = ExtractedData(insured_value=None)
        
        result = validation_engine._validate_insured_value(data)
        
        assert result.rule == "Insured Value"
        assert result.status == "FAIL"
        assert "required but was not found" in result.message

    # Vessel Name Validation Tests
    
    def test_validate_vessel_name_pass(self, validation_engine):
        """Test vessel name validation with valid vessel in registry."""
        data = ExtractedData(vessel_name="Ocean Explorer")
        
        result = validation_engine._validate_vessel_name(data)
        
        assert result.rule == "Vessel Name"
        assert result.status == "PASS"
        assert "Ocean Explorer" in result.message
        assert "approved registry" in result.message
    
    def test_validate_vessel_name_pass_case_insensitive(self, validation_engine):
        """Test vessel name validation with case-insensitive matching."""
        data = ExtractedData(vessel_name="OCEAN EXPLORER")
        
        result = validation_engine._validate_vessel_name(data)
        
        assert result.rule == "Vessel Name"
        assert result.status == "PASS"
        assert "OCEAN EXPLORER" in result.message
    
    def test_validate_vessel_name_pass_with_whitespace(self, validation_engine):
        """Test vessel name validation with extra whitespace."""
        data = ExtractedData(vessel_name="  Ocean Explorer  ")
        
        result = validation_engine._validate_vessel_name(data)
        
        assert result.rule == "Vessel Name"
        assert result.status == "PASS"
    
    def test_validate_vessel_name_fail_not_in_registry(self, validation_engine):
        """Test vessel name validation with vessel not in registry."""
        data = ExtractedData(vessel_name="Unknown Vessel")
        
        result = validation_engine._validate_vessel_name(data)
        
        assert result.rule == "Vessel Name"
        assert result.status == "FAIL"
        assert "Unknown Vessel" in result.message
        assert "not in the approved registry" in result.message
    
    def test_validate_vessel_name_fail_none(self, validation_engine):
        """Test vessel name validation with None value."""
        data = ExtractedData(vessel_name=None)
        
        result = validation_engine._validate_vessel_name(data)
        
        assert result.rule == "Vessel Name"
        assert result.status == "FAIL"
        assert "required but was not found" in result.message
    
    def test_validate_vessel_name_fail_empty_string(self, validation_engine):
        """Test vessel name validation with empty string."""
        data = ExtractedData(vessel_name="")
        
        result = validation_engine._validate_vessel_name(data)
        
        assert result.rule == "Vessel Name"
        assert result.status == "FAIL"
        assert "required but was not found" in result.message

    # Completeness Check Tests
    
    def test_validate_completeness_pass(self, validation_engine):
        """Test completeness validation with valid policy number."""
        data = ExtractedData(policy_number="POL-2024-001")
        
        result = validation_engine._validate_completeness(data)
        
        assert result.rule == "Completeness Check"
        assert result.status == "PASS"
        assert "POL-2024-001" in result.message
    
    def test_validate_completeness_fail_none(self, validation_engine):
        """Test completeness validation with None policy number."""
        data = ExtractedData(policy_number=None)
        
        result = validation_engine._validate_completeness(data)
        
        assert result.rule == "Completeness Check"
        assert result.status == "FAIL"
        assert "required but was not found" in result.message
    
    def test_validate_completeness_fail_empty_string(self, validation_engine):
        """Test completeness validation with empty policy number."""
        data = ExtractedData(policy_number="")
        
        result = validation_engine._validate_completeness(data)
        
        assert result.rule == "Completeness Check"
        assert result.status == "FAIL"
        assert "required but was not found" in result.message
    
    def test_validate_completeness_fail_whitespace_only(self, validation_engine):
        """Test completeness validation with whitespace-only policy number."""
        data = ExtractedData(policy_number="   ")
        
        result = validation_engine._validate_completeness(data)
        
        assert result.rule == "Completeness Check"
        assert result.status == "FAIL"
        assert "cannot be empty or only whitespace" in result.message

    # Integration Tests - validate_policy_data
    
    def test_validate_policy_data_all_pass(self, validation_engine, valid_extracted_data):
        """Test complete validation with all rules passing."""
        results = validation_engine.validate_policy_data(valid_extracted_data)
        
        assert len(results) == 4
        assert all(result.status == "PASS" for result in results)
        
        rule_names = [result.rule for result in results]
        expected_rules = ["Date Consistency", "Insured Value", "Vessel Name", "Completeness Check"]
        assert all(rule in rule_names for rule in expected_rules)
    
    def test_validate_policy_data_mixed_results(self, validation_engine):
        """Test complete validation with mixed pass/fail results."""
        data = ExtractedData(
            policy_number="POL-2024-001",  # PASS
            vessel_name="Unknown Vessel",   # FAIL
            policy_start_date="2024-01-01", # PASS (with end date)
            policy_end_date="2024-12-31",   # PASS
            insured_value=-1000.0           # FAIL
        )
        
        results = validation_engine.validate_policy_data(data)
        
        assert len(results) == 4
        
        # Check specific results
        pass_count = sum(1 for result in results if result.status == "PASS")
        fail_count = sum(1 for result in results if result.status == "FAIL")
        
        assert pass_count == 2  # Date Consistency and Completeness Check
        assert fail_count == 2  # Vessel Name and Insured Value
    
    def test_validate_policy_data_all_fail(self, validation_engine):
        """Test complete validation with all rules failing."""
        data = ExtractedData(
            policy_number=None,             # FAIL
            vessel_name="Unknown Vessel",   # FAIL
            policy_start_date="2024-12-31", # FAIL (end before start)
            policy_end_date="2024-01-01",   # FAIL
            insured_value=-1000.0           # FAIL
        )
        
        results = validation_engine.validate_policy_data(data)
        
        assert len(results) == 4
        assert all(result.status == "FAIL" for result in results)
    
    def test_validate_policy_data_empty_data(self, validation_engine):
        """Test complete validation with empty ExtractedData."""
        data = ExtractedData()
        
        results = validation_engine.validate_policy_data(data)
        
        assert len(results) == 4
        assert all(result.status == "FAIL" for result in results)

    # Vessel Registry Loading Tests
    
    def test_load_vessel_registry_success(self, tmp_path):
        """Test successful vessel registry loading."""
        test_vessels = ["Vessel A", "Vessel B", "Vessel C"]
        registry_file = tmp_path / "vessels.json"
        registry_file.write_text(json.dumps(test_vessels))
        
        engine = ValidationEngine(vessel_registry_path=str(registry_file))
        
        assert len(engine._vessel_registry) == 3
        assert "vessel a" in engine._vessel_registry  # Lowercase normalized
        assert "vessel b" in engine._vessel_registry
        assert "vessel c" in engine._vessel_registry
    
    def test_load_vessel_registry_file_not_found(self):
        """Test vessel registry loading with missing file."""
        with pytest.raises(FileNotFoundError) as exc_info:
            ValidationEngine(vessel_registry_path="nonexistent.json")
        
        assert "Vessel registry file not found" in str(exc_info.value)
    
    def test_load_vessel_registry_invalid_json(self, tmp_path):
        """Test vessel registry loading with invalid JSON."""
        registry_file = tmp_path / "invalid.json"
        registry_file.write_text("invalid json content")
        
        with pytest.raises(json.JSONDecodeError):
            ValidationEngine(vessel_registry_path=str(registry_file))
    
    def test_load_vessel_registry_invalid_format(self, tmp_path):
        """Test vessel registry loading with invalid format (not array)."""
        registry_file = tmp_path / "invalid_format.json"
        registry_file.write_text('{"vessels": ["A", "B"]}')  # Object instead of array
        
        with pytest.raises(ValueError) as exc_info:
            ValidationEngine(vessel_registry_path=str(registry_file))
        
        assert "must be a JSON array" in str(exc_info.value)
    
    def test_refresh_vessel_registry(self, tmp_path):
        """Test vessel registry refresh functionality."""
        # Create initial registry
        test_vessels = ["Vessel A", "Vessel B"]
        registry_file = tmp_path / "vessels.json"
        registry_file.write_text(json.dumps(test_vessels))
        
        engine = ValidationEngine(vessel_registry_path=str(registry_file))
        assert len(engine._vessel_registry) == 2
        
        # Update registry file
        updated_vessels = ["Vessel A", "Vessel B", "Vessel C", "Vessel D"]
        registry_file.write_text(json.dumps(updated_vessels))
        
        # Refresh and verify
        engine.refresh_vessel_registry()
        assert len(engine._vessel_registry) == 4
        assert "vessel c" in engine._vessel_registry
        assert "vessel d" in engine._vessel_registry

    # Error Handling Tests
    
    def test_validate_policy_data_handles_validation_errors(self, validation_engine, mocker):
        """Test that validation handles individual rule errors gracefully."""
        # Mock one validation method to raise an exception
        mocker.patch.object(
            validation_engine, 
            '_validate_date_consistency',
            side_effect=Exception("Test error")
        )
        
        data = ExtractedData(policy_number="POL-001")
        results = validation_engine.validate_policy_data(data)
        
        # Should still return results for other rules
        assert len(results) == 4
        
        # Find the failed rule result
        date_result = next(r for r in results if r.rule == "Date Consistency")
        assert date_result.status == "FAIL"
        assert "Validation rule execution failed" in date_result.message
    
    def test_validate_policy_data_critical_error(self, validation_engine, mocker):
        """Test validation with critical system error."""
        # Mock the entire validation process to fail
        mocker.patch.object(
            validation_engine,
            '_validate_date_consistency',
            side_effect=Exception("Critical error")
        )
        mocker.patch.object(
            validation_engine,
            '_validate_insured_value', 
            side_effect=Exception("Critical error")
        )
        mocker.patch.object(
            validation_engine,
            '_validate_vessel_name',
            side_effect=Exception("Critical error") 
        )
        mocker.patch.object(
            validation_engine,
            '_validate_completeness',
            side_effect=Exception("Critical error")
        )
        
        data = ExtractedData()
        results = validation_engine.validate_policy_data(data)
        
        # Should return error results for all rules
        assert len(results) == 4
        assert all(result.status == "FAIL" for result in results)
        assert all("Validation rule execution failed" in result.message for result in results)

    # Edge Cases and Boundary Tests
    
    def test_vessel_registry_with_mixed_case_and_whitespace(self, tmp_path):
        """Test vessel registry handles mixed case and whitespace properly."""
        test_vessels = [
            "  Ocean Explorer  ",
            "SEA VOYAGER",
            "maritime princess",
            "Blue Horizon"
        ]
        registry_file = tmp_path / "vessels.json"
        registry_file.write_text(json.dumps(test_vessels))
        
        engine = ValidationEngine(vessel_registry_path=str(registry_file))
        
        # Test that all variations are normalized and accessible
        assert "ocean explorer" in engine._vessel_registry
        assert "sea voyager" in engine._vessel_registry
        assert "maritime princess" in engine._vessel_registry
        assert "blue horizon" in engine._vessel_registry
    
    def test_vessel_registry_filters_non_string_values(self, tmp_path):
        """Test vessel registry filters out non-string values."""
        test_vessels = [
            "Valid Vessel",
            123,  # Invalid - number
            None,  # Invalid - None
            "",    # Invalid - empty string
            "Another Valid Vessel"
        ]
        registry_file = tmp_path / "vessels.json"
        registry_file.write_text(json.dumps(test_vessels))
        
        engine = ValidationEngine(vessel_registry_path=str(registry_file))
        
        # Should only contain valid string vessels
        assert len(engine._vessel_registry) == 2
        assert "valid vessel" in engine._vessel_registry
        assert "another valid vessel" in engine._vessel_registry
    
    def test_date_validation_edge_cases(self, validation_engine):
        """Test date validation with various edge cases."""
        # Test leap year
        data = ExtractedData(
            policy_start_date="2024-02-29",  # Valid leap year date
            policy_end_date="2024-03-01"
        )
        result = validation_engine._validate_date_consistency(data)
        assert result.status == "PASS"
        
        # Test year boundaries
        data = ExtractedData(
            policy_start_date="2023-12-31",
            policy_end_date="2024-01-01"
        )
        result = validation_engine._validate_date_consistency(data)
        assert result.status == "PASS"
    
    def test_insured_value_precision(self, validation_engine):
        """Test insured value validation with various precision values."""
        # Test very small positive value
        data = ExtractedData(insured_value=0.001)
        result = validation_engine._validate_insured_value(data)
        assert result.status == "PASS"
        
        # Test large value
        data = ExtractedData(insured_value=999999999.99)
        result = validation_engine._validate_insured_value(data)
        assert result.status == "PASS"
        
        # Test very small negative value
        data = ExtractedData(insured_value=-0.001)
        result = validation_engine._validate_insured_value(data)
        assert result.status == "FAIL"