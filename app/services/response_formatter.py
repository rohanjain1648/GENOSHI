"""
Response formatting utilities for the document validation service.

This module provides utilities for formatting successful responses
and handling response metadata.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models import ExtractedData, ValidationResponse, ValidationResult

logger = logging.getLogger(__name__)


class ResponseFormatter:
    """
    Utility class for formatting API responses.
    
    This class provides:
    - Consistent response formatting
    - Response metadata generation
    - Response validation and sanitization
    - Response logging utilities
    """
    
    def __init__(self, service_version: str = "1.0.0"):
        """
        Initialize the response formatter.
        
        Args:
            service_version: Version of the service for metadata
        """
        self.service_version = service_version
        logger.debug(f"ResponseFormatter initialized (version={service_version})")
    
    def format_validation_response(
        self,
        extracted_data: ExtractedData,
        validation_results: List[ValidationResult],
        request_id: Optional[str] = None,
        processing_time: Optional[float] = None,
        include_metadata: bool = False
    ) -> ValidationResponse:
        """
        Format a complete validation response.
        
        Args:
            extracted_data: Data extracted from the document
            validation_results: Results of validation rules
            request_id: Optional request identifier
            processing_time: Optional processing time in seconds
            include_metadata: Whether to include response metadata
            
        Returns:
            ValidationResponse: Formatted response object
            
        Raises:
            ValueError: If response data is invalid
        """
        try:
            # Validate input data
            self._validate_response_data(extracted_data, validation_results)
            
            # Create the base response
            response = ValidationResponse(
                extracted_data=extracted_data,
                validation_results=validation_results
            )
            
            # Add metadata if requested
            if include_metadata:
                metadata = self._create_response_metadata(
                    request_id=request_id,
                    processing_time=processing_time,
                    extracted_data=extracted_data,
                    validation_results=validation_results
                )
                # Note: ValidationResponse model doesn't include metadata field
                # This would require extending the model if metadata is needed
                logger.debug(f"Response metadata: {metadata}")
            
            logger.debug("Validation response formatted successfully")
            return response
            
        except Exception as e:
            error_msg = f"Failed to format validation response: {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg)
    
    def _validate_response_data(
        self, 
        extracted_data: ExtractedData, 
        validation_results: List[ValidationResult]
    ) -> None:
        """
        Validate response data before formatting.
        
        Args:
            extracted_data: Extracted data to validate
            validation_results: Validation results to validate
            
        Raises:
            ValueError: If response data is invalid
        """
        if not isinstance(extracted_data, ExtractedData):
            raise ValueError("extracted_data must be an ExtractedData instance")
        
        if not isinstance(validation_results, list):
            raise ValueError("validation_results must be a list")
        
        if not validation_results:
            raise ValueError("validation_results cannot be empty")
        
        # Validate each validation result
        for i, result in enumerate(validation_results):
            if not isinstance(result, ValidationResult):
                raise ValueError(f"validation_results[{i}] must be a ValidationResult instance")
            
            if result.status not in ["PASS", "FAIL"]:
                raise ValueError(f"validation_results[{i}] has invalid status: {result.status}")
    
    def _create_response_metadata(
        self,
        request_id: Optional[str] = None,
        processing_time: Optional[float] = None,
        extracted_data: Optional[ExtractedData] = None,
        validation_results: Optional[List[ValidationResult]] = None
    ) -> Dict[str, Any]:
        """
        Create response metadata.
        
        Args:
            request_id: Request identifier
            processing_time: Processing time in seconds
            extracted_data: Extracted data for summary
            validation_results: Validation results for summary
            
        Returns:
            Dict containing response metadata
        """
        metadata = {
            "service_version": self.service_version,
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        if request_id:
            metadata["request_id"] = request_id
        
        if processing_time is not None:
            metadata["processing_time"] = f"{processing_time:.3f}s"
        
        if extracted_data:
            metadata["extraction_summary"] = self._create_extraction_summary(extracted_data)
        
        if validation_results:
            metadata["validation_summary"] = self._create_validation_summary(validation_results)
        
        return metadata
    
    def _create_extraction_summary(self, extracted_data: ExtractedData) -> Dict[str, Any]:
        """
        Create summary of extracted data.
        
        Args:
            extracted_data: Extracted data to summarize
            
        Returns:
            Dict containing extraction summary
        """
        extracted_fields = []
        field_details = {}
        
        # Check which fields were extracted
        if extracted_data.policy_number:
            extracted_fields.append("policy_number")
            field_details["policy_number"] = len(extracted_data.policy_number)
        
        if extracted_data.vessel_name:
            extracted_fields.append("vessel_name")
            field_details["vessel_name"] = len(extracted_data.vessel_name)
        
        if extracted_data.policy_start_date:
            extracted_fields.append("policy_start_date")
            field_details["policy_start_date"] = extracted_data.policy_start_date
        
        if extracted_data.policy_end_date:
            extracted_fields.append("policy_end_date")
            field_details["policy_end_date"] = extracted_data.policy_end_date
        
        if extracted_data.insured_value is not None:
            extracted_fields.append("insured_value")
            field_details["insured_value"] = extracted_data.insured_value
        
        return {
            "fields_extracted": extracted_fields,
            "field_count": len(extracted_fields),
            "total_fields": 5,
            "extraction_rate": len(extracted_fields) / 5,
            "field_details": field_details
        }
    
    def _create_validation_summary(self, validation_results: List[ValidationResult]) -> Dict[str, Any]:
        """
        Create summary of validation results.
        
        Args:
            validation_results: Validation results to summarize
            
        Returns:
            Dict containing validation summary
        """
        passed_count = sum(1 for result in validation_results if result.status == "PASS")
        failed_count = len(validation_results) - passed_count
        
        # Group results by status
        passed_rules = [result.rule for result in validation_results if result.status == "PASS"]
        failed_rules = [result.rule for result in validation_results if result.status == "FAIL"]
        
        return {
            "total_rules": len(validation_results),
            "passed_count": passed_count,
            "failed_count": failed_count,
            "success_rate": passed_count / len(validation_results) if validation_results else 0,
            "passed_rules": passed_rules,
            "failed_rules": failed_rules,
            "overall_status": "PASS" if failed_count == 0 else "FAIL"
        }
    
    def create_response_summary_for_logging(
        self, 
        response: ValidationResponse,
        processing_time: Optional[float] = None,
        request_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a summary of the response suitable for logging.
        
        Args:
            response: The validation response
            processing_time: Optional processing time
            request_id: Optional request identifier
            
        Returns:
            Dict containing response summary for logging
        """
        try:
            extraction_summary = self._create_extraction_summary(response.extracted_data)
            validation_summary = self._create_validation_summary(response.validation_results)
            
            summary = {
                "extraction": {
                    "fields_extracted": extraction_summary["field_count"],
                    "extraction_rate": f"{extraction_summary['extraction_rate']:.1%}"
                },
                "validation": {
                    "rules_passed": f"{validation_summary['passed_count']}/{validation_summary['total_rules']}",
                    "success_rate": f"{validation_summary['success_rate']:.1%}",
                    "overall_status": validation_summary["overall_status"]
                }
            }
            
            if processing_time is not None:
                summary["processing_time"] = f"{processing_time:.3f}s"
            
            if request_id:
                summary["request_id"] = request_id
            
            return summary
            
        except Exception as e:
            logger.warning(f"Failed to create response summary for logging: {str(e)}")
            return {"error": "Failed to create summary"}
    
    def sanitize_response_for_logging(self, response: ValidationResponse) -> Dict[str, Any]:
        """
        Create a sanitized version of the response for logging.
        
        Args:
            response: The validation response to sanitize
            
        Returns:
            Dict containing sanitized response data
        """
        try:
            sanitized = {
                "extracted_data": {
                    "policy_number": "***" if response.extracted_data.policy_number else None,
                    "vessel_name": response.extracted_data.vessel_name,  # Vessel names are not sensitive
                    "policy_start_date": response.extracted_data.policy_start_date,
                    "policy_end_date": response.extracted_data.policy_end_date,
                    "insured_value": response.extracted_data.insured_value
                },
                "validation_results": [
                    {
                        "rule": result.rule,
                        "status": result.status,
                        "message_length": len(result.message)
                    }
                    for result in response.validation_results
                ]
            }
            
            return sanitized
            
        except Exception as e:
            logger.warning(f"Failed to sanitize response for logging: {str(e)}")
            return {"error": "Failed to sanitize response"}
    
    def validate_response_completeness(self, response: ValidationResponse) -> Dict[str, Any]:
        """
        Validate that the response is complete and well-formed.
        
        Args:
            response: The validation response to check
            
        Returns:
            Dict containing validation results
        """
        issues = []
        warnings = []
        
        # Check extracted data completeness
        extracted_data = response.extracted_data
        if not extracted_data.policy_number:
            issues.append("Missing policy_number")
        if not extracted_data.vessel_name:
            warnings.append("Missing vessel_name")
        if not extracted_data.policy_start_date:
            warnings.append("Missing policy_start_date")
        if not extracted_data.policy_end_date:
            warnings.append("Missing policy_end_date")
        if extracted_data.insured_value is None:
            warnings.append("Missing insured_value")
        
        # Check validation results
        if not response.validation_results:
            issues.append("No validation results")
        else:
            expected_rules = {"Date Consistency", "Insured Value", "Vessel Name", "Completeness Check"}
            actual_rules = {result.rule for result in response.validation_results}
            missing_rules = expected_rules - actual_rules
            if missing_rules:
                issues.append(f"Missing validation rules: {missing_rules}")
        
        return {
            "is_valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "completeness_score": self._calculate_completeness_score(response)
        }
    
    def _calculate_completeness_score(self, response: ValidationResponse) -> float:
        """
        Calculate a completeness score for the response.
        
        Args:
            response: The validation response
            
        Returns:
            Float between 0 and 1 representing completeness
        """
        score = 0.0
        total_weight = 0.0
        
        # Extracted data weights
        data_weights = {
            "policy_number": 0.3,
            "vessel_name": 0.2,
            "policy_start_date": 0.15,
            "policy_end_date": 0.15,
            "insured_value": 0.2
        }
        
        extracted_data = response.extracted_data
        if extracted_data.policy_number:
            score += data_weights["policy_number"]
        if extracted_data.vessel_name:
            score += data_weights["vessel_name"]
        if extracted_data.policy_start_date:
            score += data_weights["policy_start_date"]
        if extracted_data.policy_end_date:
            score += data_weights["policy_end_date"]
        if extracted_data.insured_value is not None:
            score += data_weights["insured_value"]
        
        total_weight += sum(data_weights.values())
        
        # Validation results weight (all rules should be present)
        expected_rule_count = 4
        actual_rule_count = len(response.validation_results)
        validation_weight = 0.2
        
        if actual_rule_count >= expected_rule_count:
            score += validation_weight
        else:
            score += validation_weight * (actual_rule_count / expected_rule_count)
        
        total_weight += validation_weight
        
        return score / total_weight if total_weight > 0 else 0.0