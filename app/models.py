"""
Pydantic models for the Insurance Document Validation API.

This module defines all data models used for API contracts, including
request/response models and validation result structures.
"""

import re
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict


class DocumentRequest(BaseModel):
    """Request model for document validation endpoint."""
    
    model_config = ConfigDict(
        str_strip_whitespace=True,  # Strip whitespace from strings
        validate_assignment=True,   # Validate on assignment
        extra='forbid'             # Forbid extra fields
    )
    
    document_text: str = Field(
        ..., 
        min_length=1, 
        max_length=100000,  # 100KB limit for security
        description="Raw insurance document text to be processed"
    )
    
    @field_validator('document_text')
    @classmethod
    def validate_document_text(cls, v: str) -> str:
        """Validate document text is not just whitespace."""
        if not v or not v.strip():
            raise ValueError('Document text cannot be empty or only whitespace')
        return v.strip()


class ExtractedData(BaseModel):
    """Model for AI-extracted policy data with optional fields."""
    
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra='forbid'
    )
    
    policy_number: Optional[str] = Field(
        None, 
        description="Extracted policy number"
    )
    vessel_name: Optional[str] = Field(
        None, 
        description="Extracted vessel name"
    )
    policy_start_date: Optional[str] = Field(
        None, 
        description="Policy start date in ISO format (YYYY-MM-DD)"
    )
    policy_end_date: Optional[str] = Field(
        None, 
        description="Policy end date in ISO format (YYYY-MM-DD)"
    )
    insured_value: Optional[float] = Field(
        None, 
        ge=0,  # Greater than or equal to 0
        description="Insured value as a positive number"
    )
    
    @field_validator('policy_number')
    @classmethod
    def validate_policy_number(cls, v: Optional[str]) -> Optional[str]:
        """Validate policy number format and strip whitespace."""
        if v is None:
            return v
        v = v.strip()
        if not v:  # Empty string after stripping
            return None
        return v
    
    @field_validator('vessel_name')
    @classmethod
    def validate_vessel_name(cls, v: Optional[str]) -> Optional[str]:
        """Validate vessel name and strip whitespace."""
        if v is None:
            return v
        v = v.strip()
        if not v:  # Empty string after stripping
            return None
        return v
    
    @field_validator('policy_start_date', 'policy_end_date')
    @classmethod
    def validate_date_format(cls, v: Optional[str]) -> Optional[str]:
        """Validate date is in ISO format (YYYY-MM-DD)."""
        if v is None:
            return v
        
        v = v.strip()
        if not v:
            return None
            
        # Check ISO date format (YYYY-MM-DD)
        iso_date_pattern = r'^\d{4}-\d{2}-\d{2}$'
        if not re.match(iso_date_pattern, v):
            raise ValueError(f'Date must be in ISO format (YYYY-MM-DD), got: {v}')
        
        # Validate it's a real date by parsing
        try:
            datetime.strptime(v, '%Y-%m-%d')
        except ValueError as e:
            raise ValueError(f'Invalid date: {v}') from e
            
        return v
    
    @field_validator('insured_value')
    @classmethod
    def validate_insured_value(cls, v: Optional[float]) -> Optional[float]:
        """Validate insured value is positive."""
        if v is None:
            return v
        
        if v < 0:
            raise ValueError('Insured value must be non-negative')
        
        # Round to 2 decimal places for currency
        return round(v, 2)


class ValidationResult(BaseModel):
    """Model for individual validation rule results."""
    
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra='forbid'
    )
    
    rule: str = Field(
        ..., 
        min_length=1,
        description="Name of the validation rule that was applied"
    )
    status: Literal["PASS", "FAIL"] = Field(
        ..., 
        description="Validation outcome - either PASS or FAIL"
    )
    message: str = Field(
        ..., 
        min_length=1,
        description="Descriptive message explaining the validation result"
    )
    
    @field_validator('rule', 'message')
    @classmethod
    def validate_non_empty_strings(cls, v: str) -> str:
        """Ensure strings are not empty after stripping."""
        if not v or not v.strip():
            raise ValueError('Field cannot be empty or only whitespace')
        return v.strip()


class ValidationResponse(BaseModel):
    """Complete response model for document validation API."""
    
    model_config = ConfigDict(
        validate_assignment=True,
        extra='forbid'
    )
    
    extracted_data: ExtractedData = Field(
        ..., 
        description="Data extracted from the document by AI"
    )
    validation_results: List[ValidationResult] = Field(
        ..., 
        min_length=1,  # Must have at least one validation result
        description="Results of all validation rules applied to the extracted data"
    )
    
    @field_validator('validation_results')
    @classmethod
    def validate_results_not_empty(cls, v: List[ValidationResult]) -> List[ValidationResult]:
        """Ensure validation results list is not empty."""
        if not v:
            raise ValueError('Validation results cannot be empty')
        return v


class ErrorResponse(BaseModel):
    """Model for API error responses."""
    
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra='forbid'
    )
    
    error: str = Field(
        ..., 
        min_length=1,
        description="Error type or category"
    )
    detail: str = Field(
        ..., 
        min_length=1,
        description="Detailed error message"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="UTC timestamp when the error occurred"
    )
    
    @field_validator('error', 'detail')
    @classmethod
    def validate_error_fields(cls, v: str) -> str:
        """Ensure error fields are not empty."""
        if not v or not v.strip():
            raise ValueError('Error fields cannot be empty or only whitespace')
        return v.strip()