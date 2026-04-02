"""
FastAPI application for Insurance Document Validation System.

This module provides the main FastAPI application with middleware,
endpoints, and configuration for the insurance document validation service.
"""

import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from app.ai_extractor import AIExtractor, AIExtractorError
from app.models import DocumentRequest, ValidationResponse, ErrorResponse
from app.services.document_validation_service import (
    DocumentValidationService,
    DocumentValidationServiceError,
    DocumentProcessingError,
    ServiceConfigurationError
)
from app.validation import ValidationEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global service instances
document_service: DocumentValidationService = None
ai_extractor: AIExtractor = None
validation_engine: ValidationEngine = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager for startup and shutdown events.
    
    Handles:
    - Loading environment variables and validating configuration
    - Initializing vessel registry and AI client at startup
    - Graceful shutdown handling
    """
    # Startup
    logger.info("Starting Insurance Document Validation API")
    
    try:
        # Load and validate environment variables
        await load_and_validate_configuration()
        
        # Initialize global service instances
        await initialize_services()
        
        logger.info("Application startup completed successfully")
        
    except Exception as e:
        logger.error(f"Failed to start application: {str(e)}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down Insurance Document Validation API")
    await cleanup_services()
    logger.info("Application shutdown completed")


async def load_and_validate_configuration():
    """
    Load environment variables and validate required configuration.
    
    Raises:
        ServiceConfigurationError: If required configuration is missing
    """
    logger.info("Loading and validating configuration")
    
    # Check for demo mode
    demo_mode = os.getenv("DEMO_MODE", "false").lower() == "true"
    
    if demo_mode:
        logger.info("Running in DEMO MODE - using mock AI responses")
        os.environ["GEMINI_API_KEY"] = "demo-key-for-testing"
    else:
        # Required environment variables for production
        required_env_vars = {
            "GEMINI_API_KEY": "Google Gemini API key for AI extraction"
        }
        
        missing_vars = []
        for var_name, description in required_env_vars.items():
            if not os.getenv(var_name):
                missing_vars.append(f"{var_name} ({description})")
        
        if missing_vars:
            error_msg = f"Missing required environment variables: {', '.join(missing_vars)}"
            logger.error(error_msg)
            raise ServiceConfigurationError(error_msg)
    
    # Optional environment variables with defaults
    optional_env_vars = {
        "LOG_LEVEL": "INFO",
        "MAX_RETRIES": "3",
        "VESSEL_REGISTRY_PATH": "valid_vessels.json",
        "AI_MODEL_NAME": "gemini-1.5-flash",
        "AI_TIMEOUT": "30.0",
        "CIRCUIT_BREAKER_THRESHOLD": "5",
        "CIRCUIT_BREAKER_TIMEOUT": "60"
    }
    
    for var_name, default_value in optional_env_vars.items():
        value = os.getenv(var_name, default_value)
        os.environ[var_name] = value
        logger.info(f"Configuration: {var_name}={value}")
    
    # Set log level
    log_level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper())
    logging.getLogger().setLevel(log_level)
    
    logger.info("Configuration validation completed")


async def initialize_services():
    """
    Initialize vessel registry and AI client at startup.
    
    Raises:
        ServiceConfigurationError: If service initialization fails
    """
    global document_service, ai_extractor, validation_engine
    
    logger.info("Initializing services")
    
    try:
        # Initialize AI extractor
        ai_extractor = AIExtractor(
            api_key=os.getenv("GEMINI_API_KEY"),
            model_name=os.getenv("AI_MODEL_NAME", "gemini-1.5-flash"),
            timeout=float(os.getenv("AI_TIMEOUT", "30.0")),
            max_retries=int(os.getenv("MAX_RETRIES", "3")),
            circuit_breaker_threshold=int(os.getenv("CIRCUIT_BREAKER_THRESHOLD", "5")),
            circuit_breaker_timeout=int(os.getenv("CIRCUIT_BREAKER_TIMEOUT", "60"))
        )
        logger.info("AI extractor initialized successfully")
        
        # Initialize validation engine
        vessel_registry_path = os.getenv("VESSEL_REGISTRY_PATH", "valid_vessels.json")
        validation_engine = ValidationEngine(vessel_registry_path=vessel_registry_path)
        logger.info("Validation engine initialized successfully")
        
        # Initialize document validation service
        document_service = DocumentValidationService(
            ai_extractor=ai_extractor,
            validation_engine=validation_engine
        )
        logger.info("Document validation service initialized successfully")
        
    except Exception as e:
        error_msg = f"Failed to initialize services: {str(e)}"
        logger.error(error_msg)
        raise ServiceConfigurationError(error_msg)


async def cleanup_services():
    """
    Perform graceful cleanup of services during shutdown.
    """
    global document_service, ai_extractor, validation_engine
    
    logger.info("Cleaning up services")
    
    # Reset global references
    document_service = None
    ai_extractor = None
    validation_engine = None
    
    logger.info("Service cleanup completed")


# Create FastAPI application with lifespan manager
app = FastAPI(
    title="Insurance Document Validation API",
    description="AI-powered validation system for insurance documents using generative AI and business rules",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)


# Add CORS middleware for web client support
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# Request/Response logging middleware
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """
    Middleware for logging HTTP requests and responses.
    
    Logs request details, response status, and processing time for monitoring and debugging.
    """
    start_time = time.time()
    request_id = f"req_{int(start_time * 1000)}"
    
    # Log request details
    logger.info(
        f"[{request_id}] {request.method} {request.url.path} - "
        f"Client: {request.client.host if request.client else 'unknown'}"
    )
    
    # Add request ID to request state for use in endpoints
    request.state.request_id = request_id
    
    try:
        # Process request
        response = await call_next(request)
        
        # Calculate processing time
        processing_time = time.time() - start_time
        
        # Log response details
        logger.info(
            f"[{request_id}] Response: {response.status_code} - "
            f"Processing time: {processing_time:.3f}s"
        )
        
        # Add processing time header
        response.headers["X-Processing-Time"] = f"{processing_time:.3f}s"
        response.headers["X-Request-ID"] = request_id
        
        return response
        
    except Exception as e:
        processing_time = time.time() - start_time
        logger.error(
            f"[{request_id}] Request failed: {str(e)} - "
            f"Processing time: {processing_time:.3f}s"
        )
        raise


# Error handling middleware for unhandled exceptions
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global exception handler for unhandled exceptions.
    
    Provides consistent error responses and prevents sensitive information leakage.
    """
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    logger.error(f"[{request_id}] Unhandled exception: {str(exc)}", exc_info=True)
    
    # Create error response
    error_response = ErrorResponse(
        error="Internal Server Error",
        detail="An unexpected error occurred while processing your request"
    )
    
    return JSONResponse(
        status_code=500,
        content=error_response.model_dump(),
        headers={
            "X-Request-ID": request_id
        }
    )


# Custom exception handlers for service-specific errors
@app.exception_handler(DocumentProcessingError)
async def document_processing_error_handler(request: Request, exc: DocumentProcessingError):
    """Handle document processing errors with appropriate HTTP status codes."""
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    logger.warning(f"[{request_id}] Document processing error: {str(exc)}")
    
    error_response = ErrorResponse(
        error="Document Processing Error",
        detail=str(exc)
    )
    
    return JSONResponse(
        status_code=422,  # Unprocessable Entity
        content=error_response.model_dump(),
        headers={
            "X-Request-ID": request_id
        }
    )


@app.exception_handler(ServiceConfigurationError)
async def service_configuration_error_handler(request: Request, exc: ServiceConfigurationError):
    """Handle service configuration errors."""
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    logger.error(f"[{request_id}] Service configuration error: {str(exc)}")
    
    error_response = ErrorResponse(
        error="Service Configuration Error",
        detail="Service is not properly configured. Please contact support."
    )
    
    return JSONResponse(
        status_code=503,  # Service Unavailable
        content=error_response.model_dump(),
        headers={
            "X-Request-ID": request_id
        }
    )


@app.exception_handler(AIExtractorError)
async def ai_extractor_error_handler(request: Request, exc: AIExtractorError):
    """Handle AI extractor errors."""
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    logger.warning(f"[{request_id}] AI extractor error: {str(exc)}")
    
    error_response = ErrorResponse(
        error="AI Service Error",
        detail="AI extraction service is temporarily unavailable. Please try again later."
    )
    
    return JSONResponse(
        status_code=503,  # Service Unavailable
        content=error_response.model_dump(),
        headers={
            "X-Request-ID": request_id
        }
    )


# API Endpoints

@app.post("/validate", response_model=ValidationResponse)
async def validate_document(request: DocumentRequest, http_request: Request) -> ValidationResponse:
    """
    Validate insurance document by extracting data with AI and applying business rules.
    
    This endpoint processes raw insurance document text through the complete validation workflow:
    1. AI extraction of structured policy data
    2. Business rule validation of extracted data
    3. Formatted response with extraction results and validation outcomes
    
    Args:
        request: DocumentRequest containing raw document text
        http_request: FastAPI Request object for accessing request metadata
        
    Returns:
        ValidationResponse: Complete validation results with extracted data and rule outcomes
        
    Raises:
        HTTPException: For various error conditions with appropriate status codes
    """
    request_id = getattr(http_request.state, 'request_id', 'unknown')
    
    logger.info(f"[{request_id}] Processing document validation request")
    
    # Check if service is initialized
    if document_service is None:
        logger.error(f"[{request_id}] Document service not initialized")
        raise HTTPException(
            status_code=503,
            detail="Service is not properly initialized. Please try again later."
        )
    
    try:
        # Process document through validation workflow
        response = await document_service.process_document(
            document_text=request.document_text,
            request_id=request_id
        )
        
        logger.info(f"[{request_id}] Document validation completed successfully")
        return response
        
    except DocumentProcessingError as e:
        # These are handled by the exception handler, but we can add specific logic here if needed
        logger.warning(f"[{request_id}] Document processing failed: {str(e)}")
        raise HTTPException(
            status_code=422,
            detail=str(e)
        )
        
    except DocumentValidationServiceError as e:
        logger.error(f"[{request_id}] Service error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal service error occurred"
        )
        
    except Exception as e:
        logger.error(f"[{request_id}] Unexpected error in validate endpoint: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your request"
        )


@app.get("/health")
async def health_check(request: Request) -> Dict[str, Any]:
    """
    Health check endpoint for deployment monitoring.
    
    Provides comprehensive health status including:
    - Overall service health
    - Component status (AI extractor, validation engine)
    - Configuration validation
    - Service statistics
    
    Returns:
        Dict containing health status information
    """
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    logger.debug(f"[{request_id}] Health check requested")
    
    try:
        if document_service is None:
            return {
                "status": "unhealthy",
                "timestamp": datetime.utcnow().isoformat(),
                "error": "Service not initialized",
                "request_id": request_id
            }
        
        # Get comprehensive health status
        health_status = document_service.health_check()
        health_status["request_id"] = request_id
        
        # Add service statistics
        health_status["statistics"] = document_service.get_service_statistics()
        
        logger.debug(f"[{request_id}] Health check completed: {health_status['service']}")
        return health_status
        
    except Exception as e:
        logger.error(f"[{request_id}] Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat(),
            "error": f"Health check failed: {str(e)}",
            "request_id": request_id
        }


@app.get("/")
async def root() -> Dict[str, str]:
    """
    Root endpoint providing basic API information.
    
    Returns:
        Dict with API name, version, and documentation links
    """
    return {
        "name": "Insurance Document Validation API",
        "version": "1.0.0",
        "description": "AI-powered validation system for insurance documents",
        "docs": "/docs",
        "health": "/health"
    }


if __name__ == "__main__":
    # Development server configuration
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )