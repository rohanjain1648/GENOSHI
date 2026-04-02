"""
Document validation service for orchestrating AI extraction and validation workflow.

This module provides the main service layer that coordinates between
AI extraction and business rule validation components.
"""

import logging
import time
from datetime import datetime
from typing import Optional, Dict, Any

from app.ai_extractor import AIExtractor, AIExtractorError, AIAPIError, AIResponseError, AICircuitBreakerError
from app.models import ExtractedData, ValidationResponse, ValidationResult
from app.validation import ValidationEngine

logger = logging.getLogger(__name__)


class DocumentValidationServiceError(Exception):
    """Base exception for document validation service errors."""
    pass


class ServiceConfigurationError(DocumentValidationServiceError):
    """Exception raised when service is not properly configured."""
    pass


class DocumentProcessingError(DocumentValidationServiceError):
    """Exception raised during document processing workflow."""
    pass


class DocumentValidationService:
    """
    Service for orchestrating document validation workflow.
    
    This service coordinates the complete document processing pipeline:
    1. AI extraction of structured data from raw text
    2. Business rule validation of extracted data
    3. Response formatting and error handling
    
    The service handles cross-cutting concerns like logging, error handling,
    and service-level exception handling and recovery.
    """
    
    def __init__(
        self,
        ai_extractor: Optional[AIExtractor] = None,
        validation_engine: Optional[ValidationEngine] = None,
        vessel_registry_path: str = "valid_vessels.json"
    ):
        """
        Initialize the document validation service.
        
        Args:
            ai_extractor: AI extractor instance. If None, will create default instance
            validation_engine: Validation engine instance. If None, will create default instance
            vessel_registry_path: Path to vessel registry file for validation engine
        """
        self.ai_extractor = ai_extractor or self._create_default_ai_extractor()
        self.validation_engine = validation_engine or self._create_default_validation_engine(vessel_registry_path)
        
        # Service statistics
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "ai_extraction_failures": 0,
            "validation_failures": 0,
            "service_errors": 0,
            "average_processing_time": 0.0,
            "last_request_time": None
        }
        
        logger.info("DocumentValidationService initialized successfully")
    
    def _create_default_ai_extractor(self) -> AIExtractor:
        """
        Create default AI extractor instance.
        
        Returns:
            AIExtractor: Configured AI extractor instance
            
        Raises:
            ServiceConfigurationError: If AI extractor cannot be created
        """
        try:
            return AIExtractor()
        except Exception as e:
            error_msg = f"Failed to create AI extractor: {str(e)}"
            logger.error(error_msg)
            raise ServiceConfigurationError(error_msg)
    
    def _create_default_validation_engine(self, vessel_registry_path: str) -> ValidationEngine:
        """
        Create default validation engine instance.
        
        Args:
            vessel_registry_path: Path to vessel registry file
            
        Returns:
            ValidationEngine: Configured validation engine instance
            
        Raises:
            ServiceConfigurationError: If validation engine cannot be created
        """
        try:
            return ValidationEngine(vessel_registry_path=vessel_registry_path)
        except Exception as e:
            error_msg = f"Failed to create validation engine: {str(e)}"
            logger.error(error_msg)
            raise ServiceConfigurationError(error_msg)
    
    async def process_document(self, document_text: str, request_id: Optional[str] = None) -> ValidationResponse:
        """
        Process document through complete validation workflow.
        
        This method orchestrates the entire document processing pipeline:
        1. Input validation and sanitization
        2. AI extraction of structured data
        3. Business rule validation
        4. Response formatting
        5. Error handling and recovery
        
        Args:
            document_text: Raw insurance document text to process
            request_id: Optional request identifier for logging
            
        Returns:
            ValidationResponse: Complete validation response with extracted data and results
            
        Raises:
            DocumentProcessingError: When document processing fails
            DocumentValidationServiceError: For service-level errors
        """
        request_id = request_id or f"req_{int(time.time() * 1000)}"
        start_time = time.time()
        
        logger.info(f"[{request_id}] Starting document processing workflow")
        self.stats["total_requests"] += 1
        
        try:
            # Step 1: Input validation and sanitization
            self._validate_input(document_text, request_id)
            
            # Step 2: AI extraction
            logger.info(f"[{request_id}] Starting AI extraction phase")
            extracted_data = await self._extract_data_with_error_handling(document_text, request_id)
            
            # Step 3: Business rule validation
            logger.info(f"[{request_id}] Starting validation phase")
            validation_results = self._validate_data_with_error_handling(extracted_data, request_id)
            
            # Step 4: Response formatting
            response = self._format_successful_response(extracted_data, validation_results, request_id)
            
            # Step 5: Update statistics and logging
            processing_time = time.time() - start_time
            self._update_success_statistics(processing_time)
            
            # Log response summary for debugging
            self._log_response_summary(response, processing_time, request_id)
            
            logger.info(
                f"[{request_id}] Document processing completed successfully "
                f"in {processing_time:.2f}s"
            )
            
            return response
            
        except DocumentProcessingError:
            # Re-raise processing errors as-is
            self.stats["failed_requests"] += 1
            raise
            
        except Exception as e:
            # Handle unexpected service-level errors
            self.stats["failed_requests"] += 1
            self.stats["service_errors"] += 1
            
            error_msg = f"Unexpected service error during document processing: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentValidationServiceError(error_msg)
    
    def _validate_input(self, document_text: str, request_id: str) -> None:
        """
        Validate and sanitize input document text.
        
        Args:
            document_text: Raw document text to validate
            request_id: Request identifier for logging
            
        Raises:
            DocumentProcessingError: If input validation fails
        """
        if not document_text:
            error_msg = "Document text cannot be empty or None"
            logger.error(f"[{request_id}] Input validation failed: {error_msg}")
            raise DocumentProcessingError(error_msg)
        
        if not document_text.strip():
            error_msg = "Document text cannot be only whitespace"
            logger.error(f"[{request_id}] Input validation failed: {error_msg}")
            raise DocumentProcessingError(error_msg)
        
        # Check document size (100KB limit for security)
        if len(document_text.encode('utf-8')) > 100 * 1024:
            error_msg = "Document text exceeds maximum size limit (100KB)"
            logger.error(f"[{request_id}] Input validation failed: {error_msg}")
            raise DocumentProcessingError(error_msg)
        
        logger.debug(f"[{request_id}] Input validation passed: {len(document_text)} characters")
    
    async def _extract_data_with_error_handling(self, document_text: str, request_id: str) -> ExtractedData:
        """
        Extract data using AI with comprehensive error handling.
        
        Args:
            document_text: Document text to extract data from
            request_id: Request identifier for logging
            
        Returns:
            ExtractedData: Extracted and validated data
            
        Raises:
            DocumentProcessingError: When AI extraction fails
        """
        try:
            extracted_data = await self.ai_extractor.extract_policy_data(document_text)
            logger.info(f"[{request_id}] AI extraction completed successfully")
            return extracted_data
            
        except AICircuitBreakerError as e:
            self.stats["ai_extraction_failures"] += 1
            error_msg = f"AI service temporarily unavailable (circuit breaker open): {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
            
        except AIAPIError as e:
            self.stats["ai_extraction_failures"] += 1
            error_msg = f"AI API service error: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
            
        except AIResponseError as e:
            self.stats["ai_extraction_failures"] += 1
            error_msg = f"AI response parsing error: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
            
        except AIExtractorError as e:
            self.stats["ai_extraction_failures"] += 1
            error_msg = f"AI extraction error: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
            
        except Exception as e:
            self.stats["ai_extraction_failures"] += 1
            error_msg = f"Unexpected error during AI extraction: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
    
    def _validate_data_with_error_handling(self, extracted_data: ExtractedData, request_id: str) -> list[ValidationResult]:
        """
        Validate extracted data with comprehensive error handling.
        
        Args:
            extracted_data: Data to validate
            request_id: Request identifier for logging
            
        Returns:
            List[ValidationResult]: Validation results for all rules
            
        Raises:
            DocumentProcessingError: When validation system fails
        """
        try:
            validation_results = self.validation_engine.validate_policy_data(extracted_data)
            
            if not validation_results:
                error_msg = "Validation engine returned empty results"
                logger.error(f"[{request_id}] {error_msg}")
                raise DocumentProcessingError(error_msg)
            
            # Log validation summary
            passed_count = sum(1 for result in validation_results if result.status == "PASS")
            total_count = len(validation_results)
            logger.info(
                f"[{request_id}] Validation completed: {passed_count}/{total_count} rules passed"
            )
            
            return validation_results
            
        except Exception as e:
            self.stats["validation_failures"] += 1
            error_msg = f"Validation system error: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
    
    def _format_successful_response(
        self, 
        extracted_data: ExtractedData, 
        validation_results: list[ValidationResult],
        request_id: str
    ) -> ValidationResponse:
        """
        Format successful response with extracted data and validation results.
        
        Args:
            extracted_data: Successfully extracted data
            validation_results: Validation results for all rules
            request_id: Request identifier for logging
            
        Returns:
            ValidationResponse: Formatted response
            
        Raises:
            DocumentProcessingError: If response formatting fails
        """
        try:
            response = ValidationResponse(
                extracted_data=extracted_data,
                validation_results=validation_results
            )
            
            logger.debug(f"[{request_id}] Response formatted successfully")
            return response
            
        except Exception as e:
            error_msg = f"Failed to format response: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise DocumentProcessingError(error_msg)
    
    def _update_success_statistics(self, processing_time: float) -> None:
        """
        Update service statistics for successful request.
        
        Args:
            processing_time: Time taken to process the request in seconds
        """
        self.stats["successful_requests"] += 1
        self.stats["last_request_time"] = datetime.utcnow()
        
        # Update rolling average processing time
        current_avg = self.stats["average_processing_time"]
        successful_count = self.stats["successful_requests"]
        
        if successful_count == 1:
            self.stats["average_processing_time"] = processing_time
        else:
            self.stats["average_processing_time"] = (
                (current_avg * (successful_count - 1) + processing_time) / successful_count
            )
    
    def get_service_statistics(self) -> dict:
        """
        Get comprehensive service statistics.
        
        Returns:
            Dict containing service performance metrics
        """
        stats = self.stats.copy()
        
        # Calculate success rate
        total_requests = stats["total_requests"]
        if total_requests > 0:
            stats["success_rate"] = stats["successful_requests"] / total_requests
        else:
            stats["success_rate"] = 0.0
        
        # Add AI extractor statistics
        if hasattr(self.ai_extractor, 'get_statistics'):
            stats["ai_extractor_stats"] = self.ai_extractor.get_statistics()
        
        # Format timestamps
        if stats["last_request_time"]:
            stats["last_request_time"] = stats["last_request_time"].isoformat()
        
        return stats
    
    def reset_statistics(self) -> None:
        """Reset all service statistics."""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "ai_extraction_failures": 0,
            "validation_failures": 0,
            "service_errors": 0,
            "average_processing_time": 0.0,
            "last_request_time": None
        }
        
        # Reset AI extractor statistics if available
        if hasattr(self.ai_extractor, 'reset_statistics'):
            self.ai_extractor.reset_statistics()
        
        logger.info("Service statistics reset")
    
    def refresh_vessel_registry(self) -> None:
        """
        Refresh the vessel registry in the validation engine.
        
        This method allows updating the vessel registry without restarting the service.
        """
        try:
            self.validation_engine.refresh_vessel_registry()
            logger.info("Vessel registry refreshed successfully")
        except Exception as e:
            error_msg = f"Failed to refresh vessel registry: {str(e)}"
            logger.error(error_msg)
            raise DocumentValidationServiceError(error_msg)
    
    def health_check(self) -> dict:
        """
        Perform service health check.
        
        Returns:
            Dict containing health status information
        """
        health_status = {
            "service": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "components": {}
        }
        
        # Check AI extractor health
        try:
            ai_info = self.ai_extractor.get_client_info()
            health_status["components"]["ai_extractor"] = {
                "status": "healthy",
                "api_key_configured": ai_info["api_key_configured"],
                "circuit_breaker_state": ai_info["circuit_breaker_state"]
            }
        except Exception as e:
            health_status["components"]["ai_extractor"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            health_status["service"] = "degraded"
        
        # Check validation engine health
        try:
            # Simple check - try to access vessel registry
            vessel_count = len(self.validation_engine._vessel_registry)
            health_status["components"]["validation_engine"] = {
                "status": "healthy",
                "vessel_registry_loaded": vessel_count > 0,
                "vessel_count": vessel_count
            }
        except Exception as e:
            health_status["components"]["validation_engine"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            health_status["service"] = "degraded"
        
        return health_status
    
    def _log_response_summary(self, response: ValidationResponse, processing_time: float, request_id: str) -> None:
        """
        Log response summary for debugging.
        
        Args:
            response: The validation response
            processing_time: Time taken to process the request
            request_id: Request identifier for logging
        """
        try:
            # Create response summary for logging
            extracted_fields = []
            if response.extracted_data.policy_number:
                extracted_fields.append("policy_number")
            if response.extracted_data.vessel_name:
                extracted_fields.append("vessel_name")
            if response.extracted_data.policy_start_date:
                extracted_fields.append("policy_start_date")
            if response.extracted_data.policy_end_date:
                extracted_fields.append("policy_end_date")
            if response.extracted_data.insured_value is not None:
                extracted_fields.append("insured_value")
            
            # Count validation results
            passed_validations = sum(1 for result in response.validation_results if result.status == "PASS")
            total_validations = len(response.validation_results)
            
            summary = {
                "extracted_fields": extracted_fields,
                "extracted_field_count": len(extracted_fields),
                "validation_results": f"{passed_validations}/{total_validations} passed",
                "processing_time": f"{processing_time:.3f}s"
            }
            
            logger.info(f"[{request_id}] Response summary: {summary}")
            
        except Exception as e:
            logger.warning(f"[{request_id}] Failed to create response summary: {str(e)}")
    
    def create_response_metadata(self, processing_time: float, request_id: str) -> Dict[str, Any]:
        """
        Create metadata for successful responses.
        
        Args:
            processing_time: Time taken to process the request
            request_id: Request identifier
            
        Returns:
            Dict containing response metadata
        """
        return {
            "request_id": request_id,
            "processing_time": f"{processing_time:.3f}s",
            "timestamp": datetime.utcnow().isoformat(),
            "service_version": "1.0.0",
            "ai_model": getattr(self.ai_extractor, 'model_name', 'unknown')
        }