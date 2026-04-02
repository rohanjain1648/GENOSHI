"""
AI Extractor module for insurance document processing.

This module handles integration with Google's Gemini AI API to extract
structured data from unstructured insurance document text.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold

from .models import ExtractedData


# Configure logging
logger = logging.getLogger(__name__)


class AIExtractorError(Exception):
    """Base exception for AI extractor errors."""
    pass


class AIAPIError(AIExtractorError):
    """Exception raised when AI API calls fail."""
    pass


class AIResponseError(AIExtractorError):
    """Exception raised when AI response is malformed or invalid."""
    pass


class AICircuitBreakerError(AIExtractorError):
    """Exception raised when circuit breaker is open."""
    pass


class CircuitBreaker:
    """
    Circuit breaker implementation for AI API calls.
    
    Prevents cascading failures by temporarily stopping requests
    when failure rate exceeds threshold.
    """
    
    def __init__(
        self, 
        failure_threshold: int = 5, 
        recovery_timeout: int = 60,
        expected_exception: type = AIAPIError
    ):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
            expected_exception: Exception type that triggers circuit breaker
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
        
        logger.info(
            f"Circuit breaker initialized: threshold={failure_threshold}, "
            f"timeout={recovery_timeout}s"
        )
    
    async def call(self, func, *args, **kwargs):
        """
        Execute function with circuit breaker protection.
        
        Args:
            func: Async function to execute
            *args, **kwargs: Arguments for the function
            
        Returns:
            Function result
            
        Raises:
            AICircuitBreakerError: When circuit is open
        """
        if self.state == "OPEN":
            if self._should_attempt_reset():
                self.state = "HALF_OPEN"
                logger.info("Circuit breaker transitioning to HALF_OPEN")
            else:
                raise AICircuitBreakerError(
                    f"Circuit breaker is OPEN. Next attempt in "
                    f"{self._time_until_reset():.1f} seconds"
                )
        
        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
            
        except self.expected_exception as e:
            self._on_failure()
            raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self.last_failure_time is None:
            return True
        return time.time() - self.last_failure_time >= self.recovery_timeout
    
    def _time_until_reset(self) -> float:
        """Calculate seconds until next reset attempt."""
        if self.last_failure_time is None:
            return 0
        return self.recovery_timeout - (time.time() - self.last_failure_time)
    
    def _on_success(self):
        """Handle successful call."""
        if self.state == "HALF_OPEN":
            self.state = "CLOSED"
            self.failure_count = 0
            logger.info("Circuit breaker reset to CLOSED")
    
    def _on_failure(self):
        """Handle failed call."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            logger.warning(
                f"Circuit breaker OPENED after {self.failure_count} failures"
            )


class AIExtractor:
    """
    AI-powered extractor for insurance document data using Google Gemini API.
    
    This class handles:
    - Gemini API client configuration with JSON mode
    - Environment variable management for API key
    - Connection pooling and timeout configuration
    - Async methods for document processing
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = "gemini-1.5-flash",
        timeout: float = 30.0,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        circuit_breaker_threshold: int = 5,
        circuit_breaker_timeout: int = 60
    ):
        """
        Initialize the AI extractor with Gemini API configuration.
        
        Args:
            api_key: Gemini API key. If None, will read from GEMINI_API_KEY env var
            model_name: Name of the Gemini model to use
            timeout: Request timeout in seconds
            max_retries: Maximum number of retry attempts
            base_delay: Base delay for exponential backoff (seconds)
            max_delay: Maximum delay between retries (seconds)
            circuit_breaker_threshold: Failures before circuit breaker opens
            circuit_breaker_timeout: Seconds before circuit breaker reset attempt
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        
        if not self.api_key:
            raise AIExtractorError(
                "GEMINI_API_KEY environment variable is required"
            )
        
        # Configure the Gemini API
        genai.configure(api_key=self.api_key)
        
        # Initialize the model with JSON mode configuration
        self.model = genai.GenerativeModel(
            model_name=self.model_name,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                temperature=0.1,  # Low temperature for consistent extraction
                top_p=0.8,
                top_k=40,
                max_output_tokens=2048,
            ),
            safety_settings={
                HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
            }
        )
        
        # Initialize circuit breaker
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=circuit_breaker_threshold,
            recovery_timeout=circuit_breaker_timeout,
            expected_exception=AIAPIError
        )
        
        # Request statistics
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "retry_attempts": 0,
            "circuit_breaker_trips": 0,
            "last_request_time": None,
            "average_response_time": 0.0
        }
        
        logger.info(
            f"AIExtractor initialized with model {model_name}, "
            f"timeout {timeout}s, max_retries {max_retries}, "
            f"circuit_breaker_threshold {circuit_breaker_threshold}"
        )
    
    async def extract_policy_data(self, document_text: str) -> ExtractedData:
        """
        Extract structured policy data from raw document text using AI with retry logic.
        
        Args:
            document_text: Raw insurance document text to process
            
        Returns:
            ExtractedData: Structured data extracted from the document
            
        Raises:
            AIAPIError: When API calls fail after all retries
            AIResponseError: When AI response is malformed
            AIExtractorError: For other extraction errors
            AICircuitBreakerError: When circuit breaker is open
        """
        if not document_text or not document_text.strip():
            raise AIExtractorError("Document text cannot be empty")
        
        request_id = f"req_{int(time.time() * 1000)}"
        start_time = time.time()
        
        logger.info(f"[{request_id}] Starting AI extraction for document")
        self.stats["total_requests"] += 1
        
        try:
            # Create the extraction prompt
            prompt = self._create_extraction_prompt(document_text)
            
            # Execute with circuit breaker and retry logic
            response = await self.circuit_breaker.call(
                self._generate_response_with_retry, 
                prompt, 
                request_id
            )
            
            # Parse and validate the response
            extracted_data = self._parse_ai_response(response)
            
            # Update statistics
            response_time = time.time() - start_time
            self.stats["successful_requests"] += 1
            self.stats["last_request_time"] = datetime.utcnow()
            self._update_average_response_time(response_time)
            
            logger.info(
                f"[{request_id}] AI extraction completed successfully "
                f"in {response_time:.2f}s"
            )
            return extracted_data
            
        except AICircuitBreakerError:
            self.stats["circuit_breaker_trips"] += 1
            logger.error(f"[{request_id}] Circuit breaker is open")
            raise
            
        except Exception as e:
            self.stats["failed_requests"] += 1
            logger.error(f"[{request_id}] AI extraction failed: {str(e)}")
            if isinstance(e, (AIAPIError, AIResponseError, AIExtractorError, AICircuitBreakerError)):
                raise
            raise AIExtractorError(f"Unexpected error during AI extraction: {str(e)}")
    
    async def _generate_response_with_retry(self, prompt: str, request_id: str) -> str:
        """
        Generate AI response with exponential backoff retry strategy.
        
        Args:
            prompt: The prompt to send to the AI model
            request_id: Unique identifier for this request
            
        Returns:
            str: Raw response text from the AI model
            
        Raises:
            AIAPIError: When all retry attempts fail
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):  # +1 for initial attempt
            try:
                if attempt > 0:
                    # Calculate exponential backoff delay
                    delay = min(
                        self.base_delay * (2 ** (attempt - 1)),
                        self.max_delay
                    )
                    logger.info(
                        f"[{request_id}] Retry attempt {attempt}/{self.max_retries} "
                        f"after {delay:.1f}s delay"
                    )
                    await asyncio.sleep(delay)
                    self.stats["retry_attempts"] += 1
                
                # Generate response with timeout
                response = await asyncio.wait_for(
                    self._generate_response(prompt, request_id),
                    timeout=self.timeout
                )
                
                if attempt > 0:
                    logger.info(f"[{request_id}] Retry attempt {attempt} succeeded")
                
                return response
                
            except asyncio.TimeoutError as e:
                last_exception = AIAPIError(
                    f"AI extraction timed out after {self.timeout} seconds"
                )
                logger.warning(
                    f"[{request_id}] Attempt {attempt + 1} timed out "
                    f"after {self.timeout}s"
                )
                
            except Exception as e:
                last_exception = AIAPIError(f"AI API call failed: {str(e)}")
                logger.warning(
                    f"[{request_id}] Attempt {attempt + 1} failed: {str(e)}"
                )
        
        # All attempts failed
        error_msg = (
            f"AI extraction failed after {self.max_retries + 1} attempts. "
            f"Last error: {str(last_exception)}"
        )
        logger.error(f"[{request_id}] {error_msg}")
        raise AIAPIError(error_msg)
    
    def _create_extraction_prompt(self, document_text: str) -> str:
        """
        Create a comprehensive prompt for insurance document data extraction.
        
        Args:
            document_text: Raw document text to include in prompt
            
        Returns:
            str: Formatted prompt for AI extraction
        """
        prompt = f"""
You are an expert insurance document parser specializing in marine insurance policies. Your task is to extract specific policy information from the document text and return it as a valid JSON object.

FIELD-SPECIFIC EXTRACTION INSTRUCTIONS:

1. POLICY_NUMBER (string):
   - Look for: "Policy No:", "Policy Number:", "Policy #:", "Certificate No:", "Contract No:"
   - Common patterns: alphanumeric codes, may include hyphens or slashes
   - Examples: "POL-2024-001", "INS123456", "MARINE-POL-789"
   - If multiple numbers exist, prioritize the main policy identifier
   - Set to null if no clear policy number is found

2. VESSEL_NAME (string):
   - Look for: vessel names, boat names, ship names
   - Common contexts: "Vessel:", "Ship:", "Boat:", "Named Vessel:", "M/V", "S/S"
   - May be in quotes or capitalized
   - Examples: "OCEAN BREEZE", "Lady Margaret", "Sea Explorer"
   - Exclude vessel types (e.g., "yacht", "sailboat") unless part of the actual name
   - Set to null if no vessel name is clearly identified

3. POLICY_START_DATE (string, YYYY-MM-DD format):
   - Look for: "Effective Date:", "Start Date:", "From:", "Inception:", "Policy Period From:"
   - Convert ALL date formats to YYYY-MM-DD:
     * "January 15, 2024" → "2024-01-15"
     * "15/01/2024" → "2024-01-15"
     * "Jan 15, 24" → "2024-01-15"
     * "2024-01-15" → "2024-01-15"
   - Handle various separators: /, -, spaces
   - For ambiguous dates (MM/DD vs DD/MM), use context clues or assume MM/DD for US format
   - Set to null if no start date is found or date is unclear

4. POLICY_END_DATE (string, YYYY-MM-DD format):
   - Look for: "Expiry Date:", "End Date:", "To:", "Expiration:", "Policy Period To:"
   - Apply same date conversion rules as policy_start_date
   - Ensure logical consistency (end date should be after start date when both present)
   - Set to null if no end date is found or date is unclear

5. INSURED_VALUE (float):
   - Look for: "Sum Insured:", "Insured Value:", "Coverage Amount:", "Limit:", "Hull Value:"
   - Extract numeric value only, removing:
     * Currency symbols: $, £, €, USD, etc.
     * Thousands separators: commas, spaces
     * Text qualifiers: "up to", "maximum", etc.
   - Examples:
     * "$1,500,000" → 1500000.0
     * "£750,000.00" → 750000.0
     * "2.5 million USD" → 2500000.0
   - Handle written numbers: "one million" → 1000000.0
   - Set to null if no clear insured value is found

QUALITY ASSURANCE RULES:
- Only extract data you are highly confident about
- If information is ambiguous or unclear, set the field to null
- Maintain data integrity - don't guess or interpolate missing information
- Ensure dates are logically consistent (start before end)
- Verify numeric values are reasonable for insurance contexts

JSON OUTPUT FORMAT:
Return ONLY a valid JSON object with exactly these field names:
{{
  "policy_number": string or null,
  "vessel_name": string or null,
  "policy_start_date": string or null,
  "policy_end_date": string or null,
  "insured_value": number or null
}}

DOCUMENT TEXT TO ANALYZE:
{document_text}

Extract the policy information and return as JSON:
"""
        return prompt
    
    async def _generate_response(self, prompt: str, request_id: str = "unknown") -> str:
        """
        Generate AI response with proper error handling and comprehensive logging.
        
        Args:
            prompt: The prompt to send to the AI model
            request_id: Unique identifier for this request
            
        Returns:
            str: Raw response text from the AI model
            
        Raises:
            AIAPIError: When API call fails
        """
        try:
            logger.debug(f"[{request_id}] Sending request to Gemini API")
            api_start_time = time.time()
            
            # Use asyncio to run the synchronous generate_content method
            response = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: self.model.generate_content(prompt)
            )
            
            api_duration = time.time() - api_start_time
            
            if not response:
                raise AIAPIError("No response object received from AI model")
            
            if not response.text:
                raise AIAPIError("Empty response text from AI model")
            
            logger.debug(
                f"[{request_id}] AI response received: {len(response.text)} characters "
                f"in {api_duration:.2f}s"
            )
            
            # Log response metadata if available
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                usage = response.usage_metadata
                logger.debug(
                    f"[{request_id}] Token usage - "
                    f"prompt: {getattr(usage, 'prompt_token_count', 'N/A')}, "
                    f"candidates: {getattr(usage, 'candidates_token_count', 'N/A')}, "
                    f"total: {getattr(usage, 'total_token_count', 'N/A')}"
                )
            
            return response.text.strip()
            
        except Exception as e:
            error_msg = f"AI API call failed: {str(e)}"
            logger.error(f"[{request_id}] {error_msg}")
            raise AIAPIError(error_msg)
    
    def _parse_ai_response(self, response_text: str) -> ExtractedData:
        """
        Parse and validate AI response into ExtractedData model with comprehensive error handling.
        
        Args:
            response_text: Raw JSON response from AI
            
        Returns:
            ExtractedData: Validated extracted data
            
        Raises:
            AIResponseError: When response is malformed or invalid
        """
        if not response_text or not response_text.strip():
            raise AIResponseError("Empty AI response received")
        
        # Clean the response text
        cleaned_response = self._clean_ai_response(response_text)
        
        try:
            # Parse JSON response
            response_data = json.loads(cleaned_response)
            
            if not isinstance(response_data, dict):
                raise AIResponseError("AI response must be a JSON object")
            
            # Validate expected fields are present (even if null)
            expected_fields = {
                'policy_number', 'vessel_name', 'policy_start_date', 
                'policy_end_date', 'insured_value'
            }
            response_fields = set(response_data.keys())
            
            # Check for unexpected fields
            unexpected_fields = response_fields - expected_fields
            if unexpected_fields:
                logger.warning(f"Unexpected fields in AI response: {unexpected_fields}")
                # Remove unexpected fields
                response_data = {k: v for k, v in response_data.items() if k in expected_fields}
            
            # Check for missing fields (add as null)
            missing_fields = expected_fields - response_fields
            if missing_fields:
                logger.info(f"Adding missing fields as null: {missing_fields}")
                for field in missing_fields:
                    response_data[field] = None
            
            # Validate and clean field values
            response_data = self._validate_extracted_fields(response_data)
            
            # Create ExtractedData instance with validation
            extracted_data = ExtractedData(**response_data)
            
            logger.debug(f"Successfully parsed AI response: {extracted_data}")
            return extracted_data
            
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON in AI response: {str(e)}"
            logger.error(f"{error_msg}. Cleaned response: {cleaned_response[:200]}...")
            raise AIResponseError(error_msg)
        
        except Exception as e:
            error_msg = f"Failed to parse AI response: {str(e)}"
            logger.error(f"{error_msg}. Response: {cleaned_response[:200]}...")
            raise AIResponseError(error_msg)
    
    def _clean_ai_response(self, response_text: str) -> str:
        """
        Clean AI response text to extract valid JSON.
        
        Args:
            response_text: Raw response from AI
            
        Returns:
            str: Cleaned JSON string
        """
        # Remove common AI response prefixes/suffixes
        response_text = response_text.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith('```json'):
            response_text = response_text[7:]  # Remove ```json
        elif response_text.startswith('```'):
            response_text = response_text[3:]   # Remove ```
        
        if response_text.endswith('```'):
            response_text = response_text[:-3]  # Remove trailing ```
        
        # Find JSON object boundaries
        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        
        if start_idx == -1 or end_idx == -1 or start_idx >= end_idx:
            raise AIResponseError("No valid JSON object found in AI response")
        
        # Extract JSON portion
        json_text = response_text[start_idx:end_idx + 1]
        
        return json_text.strip()
    
    def _validate_extracted_fields(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and clean extracted field values.
        
        Args:
            data: Raw extracted data dictionary
            
        Returns:
            Dict with validated and cleaned field values
        """
        validated_data = {}
        
        # Validate policy_number
        policy_number = data.get('policy_number')
        if policy_number is not None:
            policy_number = str(policy_number).strip()
            validated_data['policy_number'] = policy_number if policy_number else None
        else:
            validated_data['policy_number'] = None
        
        # Validate vessel_name
        vessel_name = data.get('vessel_name')
        if vessel_name is not None:
            vessel_name = str(vessel_name).strip()
            validated_data['vessel_name'] = vessel_name if vessel_name else None
        else:
            validated_data['vessel_name'] = None
        
        # Validate dates
        for date_field in ['policy_start_date', 'policy_end_date']:
            date_value = data.get(date_field)
            if date_value is not None:
                date_value = str(date_value).strip()
                validated_data[date_field] = date_value if date_value else None
            else:
                validated_data[date_field] = None
        
        # Validate insured_value
        insured_value = data.get('insured_value')
        if insured_value is not None:
            try:
                # Convert to float if it's a string
                if isinstance(insured_value, str):
                    # Remove any remaining currency symbols or commas
                    cleaned_value = insured_value.replace(',', '').replace('$', '').replace('£', '').replace('€', '').strip()
                    insured_value = float(cleaned_value) if cleaned_value else None
                elif isinstance(insured_value, (int, float)):
                    insured_value = float(insured_value)
                else:
                    insured_value = None
                
                # Validate it's a reasonable value
                if insured_value is not None and insured_value < 0:
                    logger.warning(f"Negative insured value detected: {insured_value}, setting to null")
                    insured_value = None
                    
            except (ValueError, TypeError):
                logger.warning(f"Invalid insured_value format: {insured_value}, setting to null")
                insured_value = None
        
        validated_data['insured_value'] = insured_value
        
        return validated_data
    
    def _update_average_response_time(self, response_time: float):
        """Update the rolling average response time."""
        current_avg = self.stats["average_response_time"]
        total_successful = self.stats["successful_requests"]
        
        if total_successful == 1:
            self.stats["average_response_time"] = response_time
        else:
            # Calculate rolling average
            self.stats["average_response_time"] = (
                (current_avg * (total_successful - 1) + response_time) / total_successful
            )
    
    def get_client_info(self) -> Dict[str, Any]:
        """
        Get information about the AI client configuration.
        
        Returns:
            Dict containing client configuration details
        """
        return {
            "model_name": self.model_name,
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            "base_delay": self.base_delay,
            "max_delay": self.max_delay,
            "api_key_configured": bool(self.api_key),
            "circuit_breaker_state": self.circuit_breaker.state,
            "circuit_breaker_failures": self.circuit_breaker.failure_count,
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get AI extractor performance statistics.
        
        Returns:
            Dict containing performance metrics
        """
        stats = self.stats.copy()
        
        # Calculate success rate
        total_requests = stats["total_requests"]
        if total_requests > 0:
            stats["success_rate"] = stats["successful_requests"] / total_requests
        else:
            stats["success_rate"] = 0.0
        
        # Add circuit breaker info
        stats["circuit_breaker_state"] = self.circuit_breaker.state
        stats["circuit_breaker_failures"] = self.circuit_breaker.failure_count
        
        # Format timestamps
        if stats["last_request_time"]:
            stats["last_request_time"] = stats["last_request_time"].isoformat()
        
        return stats
    
    def reset_statistics(self):
        """Reset all performance statistics."""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "retry_attempts": 0,
            "circuit_breaker_trips": 0,
            "last_request_time": None,
            "average_response_time": 0.0
        }
        logger.info("AI extractor statistics reset")