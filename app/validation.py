"""
Validation engine for insurance document data.

This module implements business rule validation logic for extracted policy data,
including date consistency, value validation, vessel registry lookup, and completeness checks.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Set

from app.models import ExtractedData, ValidationResult

logger = logging.getLogger(__name__)


class ValidationEngine:
    """
    Engine for validating extracted insurance policy data against business rules.
    
    Implements validation rules for:
    - Date consistency (end date after start date)
    - Insured value validation (positive numbers)
    - Vessel name lookup against approved registry
    - Completeness checks for required fields
    """
    
    def __init__(self, vessel_registry_path: str = "valid_vessels.json"):
        """
        Initialize the validation engine.
        
        Args:
            vessel_registry_path: Path to the JSON file containing valid vessel names
        """
        self.vessel_registry_path = vessel_registry_path
        self._vessel_registry: Set[str] = set()
        self._load_vessel_registry()
    
    def _load_vessel_registry(self) -> None:
        """
        Load vessel registry from JSON file into memory.
        
        Raises:
            FileNotFoundError: If vessel registry file doesn't exist
            json.JSONDecodeError: If vessel registry file is corrupted
            ValueError: If vessel registry format is invalid
        """
        try:
            registry_path = Path(self.vessel_registry_path)
            
            if not registry_path.exists():
                logger.error(f"Vessel registry file not found: {self.vessel_registry_path}")
                raise FileNotFoundError(f"Vessel registry file not found: {self.vessel_registry_path}")
            
            with open(registry_path, 'r', encoding='utf-8') as f:
                vessel_data = json.load(f)
            
            if not isinstance(vessel_data, list):
                raise ValueError("Vessel registry must be a JSON array of strings")
            
            # Convert to set for O(1) lookup, normalize to lowercase for case-insensitive matching
            self._vessel_registry = {vessel.lower().strip() for vessel in vessel_data if isinstance(vessel, str)}
            
            logger.info(f"Loaded {len(self._vessel_registry)} vessels from registry")
            
        except json.JSONDecodeError as e:
            logger.error(f"Corrupted vessel registry file: {e}")
            raise json.JSONDecodeError(f"Corrupted vessel registry file: {e}", e.doc, e.pos)
        except Exception as e:
            logger.error(f"Failed to load vessel registry: {e}")
            raise
    
    def refresh_vessel_registry(self) -> None:
        """
        Refresh the vessel registry by reloading from file.
        
        This method can be called to update the registry without restarting the application.
        """
        logger.info("Refreshing vessel registry")
        self._load_vessel_registry()
    
    def _validate_date_consistency(self, data: ExtractedData) -> ValidationResult:
        """
        Validate that policy end date is after start date.
        
        Args:
            data: Extracted policy data
            
        Returns:
            ValidationResult with PASS/FAIL status and descriptive message
        """
        rule_name = "Date Consistency"
        
        # Check if both dates are present
        if not data.policy_start_date or not data.policy_end_date:
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message="Both policy start date and end date are required for date consistency validation"
            )
        
        try:
            # Parse dates using the ISO format
            start_date = datetime.strptime(data.policy_start_date, '%Y-%m-%d')
            end_date = datetime.strptime(data.policy_end_date, '%Y-%m-%d')
            
            if end_date > start_date:
                return ValidationResult(
                    rule=rule_name,
                    status="PASS",
                    message=f"Policy end date ({data.policy_end_date}) is after start date ({data.policy_start_date})"
                )
            else:
                return ValidationResult(
                    rule=rule_name,
                    status="FAIL",
                    message=f"Policy end date ({data.policy_end_date}) must be after start date ({data.policy_start_date})"
                )
                
        except ValueError as e:
            logger.error(f"Date parsing error in validation: {e}")
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message=f"Invalid date format detected during validation: {str(e)}"
            )
    
    def _validate_insured_value(self, data: ExtractedData) -> ValidationResult:
        """
        Validate that insured value is a positive number greater than zero.
        
        Args:
            data: Extracted policy data
            
        Returns:
            ValidationResult with PASS/FAIL status and descriptive message
        """
        rule_name = "Insured Value"
        
        if data.insured_value is None:
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message="Insured value is required but was not found or extracted"
            )
        
        if data.insured_value <= 0:
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message=f"Insured value must be greater than zero, got: {data.insured_value}"
            )
        
        return ValidationResult(
            rule=rule_name,
            status="PASS",
            message=f"Insured value is valid: ${data.insured_value:,.2f}"
        )
    
    def _validate_vessel_name(self, data: ExtractedData) -> ValidationResult:
        """
        Validate that vessel name exists in the approved vessels registry.
        
        Args:
            data: Extracted policy data
            
        Returns:
            ValidationResult with PASS/FAIL status and descriptive message
        """
        rule_name = "Vessel Name"
        
        if not data.vessel_name:
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message="Vessel name is required but was not found or extracted"
            )
        
        # Case-insensitive lookup
        vessel_name_lower = data.vessel_name.lower().strip()
        
        if vessel_name_lower in self._vessel_registry:
            return ValidationResult(
                rule=rule_name,
                status="PASS",
                message=f"Vessel name '{data.vessel_name}' is in the approved registry"
            )
        else:
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message=f"Vessel name '{data.vessel_name}' is not in the approved registry"
            )
    
    def _validate_completeness(self, data: ExtractedData) -> ValidationResult:
        """
        Validate that policy number is not null or empty.
        
        Args:
            data: Extracted policy data
            
        Returns:
            ValidationResult with PASS/FAIL status and descriptive message
        """
        rule_name = "Completeness Check"
        
        if not data.policy_number:
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message="Policy number is required but was not found or extracted"
            )
        
        # Additional check for meaningful content (not just whitespace)
        if not data.policy_number.strip():
            return ValidationResult(
                rule=rule_name,
                status="FAIL",
                message="Policy number cannot be empty or only whitespace"
            )
        
        return ValidationResult(
            rule=rule_name,
            status="PASS",
            message=f"Policy number is present: {data.policy_number}"
        )
    
    def validate_policy_data(self, data: ExtractedData) -> List[ValidationResult]:
        """
        Run all validation rules and collect results.
        
        This method orchestrates all validation rules and aggregates their results
        into a comprehensive validation report.
        
        Args:
            data: Extracted policy data to validate
            
        Returns:
            List of ValidationResult objects, one for each validation rule
        """
        logger.info("Starting policy data validation")
        validation_results = []
        
        try:
            # Run all validation rules
            validation_rules = [
                ("Date Consistency", self._validate_date_consistency),
                ("Insured Value", self._validate_insured_value),
                ("Vessel Name", self._validate_vessel_name),
                ("Completeness Check", self._validate_completeness)
            ]
            
            for rule_name, validation_method in validation_rules:
                try:
                    logger.debug(f"Executing validation rule: {rule_name}")
                    result = validation_method(data)
                    validation_results.append(result)
                    
                    # Log the result
                    log_level = logging.INFO if result.status == "PASS" else logging.WARNING
                    logger.log(log_level, f"{rule_name}: {result.status} - {result.message}")
                    
                except Exception as e:
                    logger.error(f"Error executing validation rule '{rule_name}': {e}")
                    # Create a FAIL result for the rule that had an error
                    error_result = ValidationResult(
                        rule=rule_name,
                        status="FAIL",
                        message=f"Validation rule execution failed: {str(e)}"
                    )
                    validation_results.append(error_result)
            
            # Log summary
            passed_count = sum(1 for result in validation_results if result.status == "PASS")
            total_count = len(validation_results)
            logger.info(f"Validation complete: {passed_count}/{total_count} rules passed")
            
            return validation_results
            
        except Exception as e:
            logger.error(f"Critical error during validation: {e}")
            # Return a single FAIL result if the entire validation process fails
            return [ValidationResult(
                rule="Validation System",
                status="FAIL",
                message=f"Critical validation system error: {str(e)}"
            )]