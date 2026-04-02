"""
Centralized error handling for the document validation service.

This module provides comprehensive error handling, response formatting,
and logging capabilities for the service layer.
"""

import logging
import traceback
from datetime import datetime
from typing import Any, Dict, Optional, Union

from fastapi import HTTPException, status
from pydantic import ValidationError

from app.ai_extractor import AIExtractorError, AIAPIError, AIResponseError, AICircuitBreakerError
from app.models import ErrorResponse
from app.services.document_validation_service import (
    DocumentValidationServiceError,
    DocumentProcessingError,
    ServiceConfigurationError
)

logger = logging.getLogger(__name__)


class ErrorHandler:
    """
    Centralized error handler for the document validation service.
    
    This class provides:
    - Centralized error handling for service layer
    - HTTP status code mapping for different error types
    - Structured error response formatting
    - Request/response logging for debugging
    - Error categorization and recovery suggestions
    """
    
    def __init__(self, enable_debug_mode: bool = False):
        """
        Initialize the error handler.
        
        Args:
            enable_debug_mode: If True, includes stack traces in error responses
        """
        self.enable_debug_mode = enable_debug_mode
        self.error_stats = {
            "total_errors": 0,
            "client_errors": 0,
            "server_errors": 0,
            "ai_service_errors": 0,
            "validation_errors": 0,
            "configuration_errors": 0,
            "last_error_time": None
        }
        
        logger.info(f"ErrorHandler initialized (debug_mode={enable_debug_mode})")
    
    def handle_service_error(
        self, 
        error: Exception, 
        request_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> HTTPException:
        """
        Handle service-level errors and convert to appropriate HTTP exceptions.
        
        Args:
            error: The exception that occurred
            request_id: Optional request identifier for logging
            context: Optional additional context for error handling
            
        Returns:
            HTTPException: Appropriate HTTP exception with status code and details
        """
        request_id = request_id or "unknown"
        context = context or {}
        
        # Update error statistics
        self.error_stats["total_errors"] += 1
        self.error_stats["last_error_time"] = datetime.utcnow()
        
        # Log the error with context
        self._log_error(error, request_id, context)
        
        # Handle different error types
        if isinstance(error, ValidationError):
            return self._handle_validation_error(error, request_id)
        
        elif isinstance(error, AICircuitBreakerError):
            return self._handle_circuit_breaker_error(error, request_id)
        
        elif isinstance(error, (AIAPIError, AIResponseError)):
            return self._handle_ai_service_error(error, request_id)
        
        elif isinstance(error, AIExtractorError):
            return self._handle_ai_extractor_error(error, request_id)
        
        elif isinstance(error, DocumentProcessingError):
            return self._handle_document_processing_error(error, request_id)
        
        elif isinstance(error, ServiceConfigurationError):
            return self._handle_configuration_error(error, request_id)
        
        elif isinstance(error, DocumentValidationServiceError):
            return self._handle_service_error_generic(error, request_id)
        
        else:
            return self._handle_unexpected_error(error, request_id)
    
    def _handle_validation_error(self, error: ValidationError, request_id: str) -> HTTPException:
        """Handle Pydantic validation errors (client errors)."""
        self.error_stats["client_errors"] += 1
        
        # Extract validation error details
        error_details = []
        for err in error.errors():
            field = " -> ".join(str(loc) for loc in err["loc"])
            message = err["msg"]
            error_details.append(f"{field}: {message}")
        
        detail = f"Request validation failed: {'; '.join(error_details)}"
        
        logger.warning(f"[{request_id}] Validation error: {detail}")
        
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=self._create_error_response(
                error_type="Validation Error",
                message=detail,
                request_id=request_id
            )
        )
    
    def _handle_circuit_breaker_error(self, error: AICircuitBreakerError, request_id: str) -> HTTPException:
        """Handle AI service circuit breaker errors."""
        self.error_stats["ai_service_errors"] += 1
        
        detail = "AI service is temporarily unavailable. Please try again later."
        
        logger.error(f"[{request_id}] Circuit breaker error: {str(error)}")
        
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=self._create_error_response(
                error_type="Service Unavailable",
                message=detail,
                request_id=request_id,
                recovery_suggestion="The AI service is temporarily unavailable due to repeated failures. Please try again in a few minutes."
            )
        )
    
    def _handle_ai_service_error(self, error: Union[AIAPIError, AIResponseError], request_id: str) -> HTTPException:
        """Handle AI API and response errors."""
        self.error_stats["ai_service_errors"] += 1
        
        if isinstance(error, AIAPIError):
            detail = "AI extraction service is currently unavailable"
            recovery_suggestion = "The AI service may be experiencing issues. Please try again later."
        else:  # AIResponseError
            detail = "AI service returned an invalid response"
            recovery_suggestion = "The AI service response was malformed. Please try again or contact support if the issue persists."
        
        logger.error(f"[{request_id}] AI service error: {str(error)}")
        
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=self._create_error_response(
                error_type="AI Service Error",
                message=detail,
                request_id=request_id,
                recovery_suggestion=recovery_suggestion
            )
        )
    
    def _handle_ai_extractor_error(self, error: AIExtractorError, request_id: str) -> HTTPException:
        """Handle general AI extractor errors."""
        self.error_stats["ai_service_errors"] += 1
        
        detail = "Document extraction failed"
        recovery_suggestion = "Please verify your document format and try again."
        
        logger.error(f"[{request_id}] AI extractor error: {str(error)}")
        
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=self._create_error_response(
                error_type="Extraction Error",
                message=detail,
                request_id=request_id,
                recovery_suggestion=recovery_suggestion
            )
        )
    
    def _handle_document_processing_error(self, error: DocumentProcessingError, request_id: str) -> HTTPException:
        """Handle document processing errors."""
        self.error_stats["validation_errors"] += 1
        
        # Determine if this is a client error or server error based on the message
        error_message = str(error).lower()
        
        if any(keyword in error_message for keyword in ["empty", "whitespace", "size limit", "invalid input"]):
            # Client error - bad input
            status_code = status.HTTP_400_BAD_REQUEST
            error_type = "Invalid Input"
            recovery_suggestion = "Please check your document text and ensure it meets the requirements."
        else:
            # Server error - processing failure
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
            error_type = "Processing Error"
            recovery_suggestion = "Document processing failed. Please try again later."
        
        logger.error(f"[{request_id}] Document processing error: {str(error)}")
        
        return HTTPException(
            status_code=status_code,
            detail=self._create_error_response(
                error_type=error_type,
                message=str(error),
                request_id=request_id,
                recovery_suggestion=recovery_suggestion
            )
        )
    
    def _handle_configuration_error(self, error: ServiceConfigurationError, request_id: str) -> HTTPException:
        """Handle service configuration errors."""
        self.error_stats["configuration_errors"] += 1
        self.error_stats["server_errors"] += 1
        
        detail = "Service configuration error"
        recovery_suggestion = "The service is not properly configured. Please contact support."
        
        logger.critical(f"[{request_id}] Configuration error: {str(error)}")
        
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=self._create_error_response(
                error_type="Configuration Error",
                message=detail,
                request_id=request_id,
                recovery_suggestion=recovery_suggestion
            )
        )
    
    def _handle_service_error_generic(self, error: DocumentValidationServiceError, request_id: str) -> HTTPException:
        """Handle generic service errors."""
        self.error_stats["server_errors"] += 1
        
        detail = "Internal service error occurred"
        recovery_suggestion = "An internal error occurred. Please try again later."
        
        logger.error(f"[{request_id}] Service error: {str(error)}")
        
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=self._create_error_response(
                error_type="Service Error",
                message=detail,
                request_id=request_id,
                recovery_suggestion=recovery_suggestion
            )
        )
    
    def _handle_unexpected_error(self, error: Exception, request_id: str) -> HTTPException:
        """Handle unexpected errors."""
        self.error_stats["server_errors"] += 1
        
        detail = "An unexpected error occurred"
        recovery_suggestion = "An unexpected error occurred. Please try again later or contact support."
        
        logger.critical(f"[{request_id}] Unexpected error: {str(error)}")
        
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=self._create_error_response(
                error_type="Unexpected Error",
                message=detail,
                request_id=request_id,
                recovery_suggestion=recovery_suggestion
            )
        )
    
    def _create_error_response(
        self,
        error_type: str,
        message: str,
        request_id: str,
        recovery_suggestion: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create structured error response.
        
        Args:
            error_type: Type/category of the error
            message: Error message
            request_id: Request identifier
            recovery_suggestion: Optional suggestion for error recovery
            
        Returns:
            Dict containing structured error response
        """
        error_response = {
            "error": error_type,
            "detail": message,
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": request_id
        }
        
        if recovery_suggestion:
            error_response["recovery_suggestion"] = recovery_suggestion
        
        return error_response
    
    def _log_error(
        self, 
        error: Exception, 
        request_id: str, 
        context: Dict[str, Any]
    ) -> None:
        """
        Log error with comprehensive context information.
        
        Args:
            error: The exception that occurred
            request_id: Request identifier
            context: Additional context information
        """
        error_info = {
            "request_id": request_id,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "context": context
        }
        
        if self.enable_debug_mode:
            error_info["stack_trace"] = traceback.format_exc()
        
        logger.error(f"Error occurred: {error_info}")
    
    def log_request(
        self, 
        request_id: str, 
        method: str, 
        path: str, 
        request_data: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Log incoming request for debugging.
        
        Args:
            request_id: Request identifier
            method: HTTP method
            path: Request path
            request_data: Optional request data (sanitized)
        """
        log_data = {
            "request_id": request_id,
            "method": method,
            "path": path,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if request_data:
            # Sanitize request data for logging (remove sensitive info)
            sanitized_data = self._sanitize_request_data(request_data)
            log_data["request_data"] = sanitized_data
        
        logger.info(f"Request received: {log_data}")
    
    def log_response(
        self, 
        request_id: str, 
        status_code: int, 
        processing_time: float,
        response_summary: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Log response for debugging.
        
        Args:
            request_id: Request identifier
            status_code: HTTP status code
            processing_time: Time taken to process request
            response_summary: Optional response summary
        """
        log_data = {
            "request_id": request_id,
            "status_code": status_code,
            "processing_time": f"{processing_time:.3f}s",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if response_summary:
            log_data["response_summary"] = response_summary
        
        logger.info(f"Response sent: {log_data}")
    
    def _sanitize_request_data(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitize request data for logging by removing sensitive information.
        
        Args:
            request_data: Raw request data
            
        Returns:
            Dict with sanitized data safe for logging
        """
        sanitized = {}
        
        for key, value in request_data.items():
            if key.lower() in ["document_text"]:
                # Truncate document text for logging
                if isinstance(value, str):
                    sanitized[key] = f"{value[:100]}..." if len(value) > 100 else value
                else:
                    sanitized[key] = str(value)[:100] + "..."
            else:
                sanitized[key] = value
        
        return sanitized
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """
        Get error handling statistics.
        
        Returns:
            Dict containing error statistics
        """
        stats = self.error_stats.copy()
        
        # Calculate error rates
        total_errors = stats["total_errors"]
        if total_errors > 0:
            stats["client_error_rate"] = stats["client_errors"] / total_errors
            stats["server_error_rate"] = stats["server_errors"] / total_errors
            stats["ai_service_error_rate"] = stats["ai_service_errors"] / total_errors
        else:
            stats["client_error_rate"] = 0.0
            stats["server_error_rate"] = 0.0
            stats["ai_service_error_rate"] = 0.0
        
        # Format timestamps
        if stats["last_error_time"]:
            stats["last_error_time"] = stats["last_error_time"].isoformat()
        
        return stats
    
    def reset_statistics(self) -> None:
        """Reset error handling statistics."""
        self.error_stats = {
            "total_errors": 0,
            "client_errors": 0,
            "server_errors": 0,
            "ai_service_errors": 0,
            "validation_errors": 0,
            "configuration_errors": 0,
            "last_error_time": None
        }
        
        logger.info("Error handler statistics reset")