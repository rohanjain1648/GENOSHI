"""
Unit tests for the AIExtractor class.

Tests cover AI API integration, prompt engineering, error handling,
retry logic, and circuit breaker functionality with comprehensive mocking.
"""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from datetime import datetime
import time

from app.ai_extractor import (
    AIExtractor, 
    AIExtractorError, 
    AIAPIError, 
    AIResponseError, 
    AICircuitBreakerError,
    CircuitBreaker
)
from app.models import ExtractedData


class TestCircuitBreaker:
    """Test suite for CircuitBreaker functionality."""
    
    @pytest.fixture
    def circuit_breaker(self):
        """Create CircuitBreaker instance for testing."""
        return CircuitBreaker(
            failure_threshold=3,
            recovery_timeout=5,
            expected_exception=AIAPIError
        )
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_closed_state_success(self, circuit_breaker):
        """Test circuit breaker in CLOSED state with successful calls."""
        async def mock_function():
            return "success"
        
        result = await circuit_breaker.call(mock_function)
        
        assert result == "success"
        assert circuit_breaker.state == "CLOSED"
        assert circuit_breaker.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_failure_counting(self, circuit_breaker):
        """Test circuit breaker failure counting."""
        async def mock_function():
            raise AIAPIError("Test error")
        
        # First two failures should not open circuit
        for i in range(2):
            with pytest.raises(AIAPIError):
                await circuit_breaker.call(mock_function)
            assert circuit_breaker.state == "CLOSED"
            assert circuit_breaker.failure_count == i + 1
        
        # Third failure should open circuit
        with pytest.raises(AIAPIError):
            await circuit_breaker.call(mock_function)
        assert circuit_breaker.state == "OPEN"
        assert circuit_breaker.failure_count == 3
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_open_state(self, circuit_breaker):
        """Test circuit breaker in OPEN state blocks calls."""
        async def mock_function():
            raise AIAPIError("Test error")
        
        # Trigger circuit breaker to open
        for _ in range(3):
            with pytest.raises(AIAPIError):
                await circuit_breaker.call(mock_function)
        
        assert circuit_breaker.state == "OPEN"
        
        # Next call should raise CircuitBreakerError
        with pytest.raises(AICircuitBreakerError) as exc_info:
            await circuit_breaker.call(mock_function)
        
        assert "Circuit breaker is OPEN" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_recovery(self, circuit_breaker):
        """Test circuit breaker HALF_OPEN state and recovery."""
        async def failing_function():
            raise AIAPIError("Test error")
        
        async def success_function():
            return "success"
        
        # Open the circuit
        for _ in range(3):
            with pytest.raises(AIAPIError):
                await circuit_breaker.call(failing_function)
        
        assert circuit_breaker.state == "OPEN"
        
        # Simulate time passing for recovery
        circuit_breaker.last_failure_time = time.time() - 10  # 10 seconds ago
        
        # Next call should transition to HALF_OPEN and succeed
        result = await circuit_breaker.call(success_function)
        
        assert result == "success"
        assert circuit_breaker.state == "CLOSED"
        assert circuit_breaker.failure_count == 0


class TestAIExtractor:
    """Test suite for AIExtractor class."""
    
    @pytest.fixture
    def mock_genai(self):
        """Mock google.generativeai module."""
        with patch('app.ai_extractor.genai') as mock:
            yield mock
    
    @pytest.fixture
    def ai_extractor(self, mock_genai):
        """Create AIExtractor instance with mocked dependencies."""
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test-api-key'}):
            return AIExtractor(
                api_key="test-api-key",
                timeout=5.0,
                max_retries=2,
                circuit_breaker_threshold=3
            )
    
    @pytest.fixture
    def mock_ai_response(self):
        """Create mock AI response object."""
        response = Mock()
        response.text = json.dumps({
            "policy_number": "POL-2024-001",
            "vessel_name": "Ocean Explorer",
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31",
            "insured_value": 1500000.0
        })
        response.usage_metadata = Mock()
        response.usage_metadata.prompt_token_count = 100
        response.usage_metadata.candidates_token_count = 50
        response.usage_metadata.total_token_count = 150
        return response
    
    def test_ai_extractor_initialization_success(self, mock_genai):
        """Test successful AIExtractor initialization."""
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test-key'}):
            extractor = AIExtractor(api_key="test-key")
            
            assert extractor.api_key == "test-key"
            assert extractor.model_name == "gemini-1.5-flash"
            assert extractor.timeout == 30.0
            assert extractor.max_retries == 3
            mock_genai.configure.assert_called_once_with(api_key="test-key")
    
    def test_ai_extractor_initialization_missing_api_key(self, mock_genai):
        """Test AIExtractor initialization with missing API key."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(AIExtractorError) as exc_info:
                AIExtractor()
            
            assert "GEMINI_API_KEY environment variable is required" in str(exc_info.value)
    
    def test_ai_extractor_initialization_from_env(self, mock_genai):
        """Test AIExtractor initialization from environment variable."""
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'env-api-key'}):
            extractor = AIExtractor()
            
            assert extractor.api_key == "env-api-key"
            mock_genai.configure.assert_called_once_with(api_key="env-api-key")
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_success(self, ai_extractor, mock_ai_response):
        """Test successful policy data extraction."""
        # Mock the model's generate_content method
        ai_extractor.model.generate_content = Mock(return_value=mock_ai_response)
        
        document_text = "Policy Number: POL-2024-001\nVessel: Ocean Explorer\n..."
        
        result = await ai_extractor.extract_policy_data(document_text)
        
        assert isinstance(result, ExtractedData)
        assert result.policy_number == "POL-2024-001"
        assert result.vessel_name == "Ocean Explorer"
        assert result.policy_start_date == "2024-01-01"
        assert result.policy_end_date == "2024-12-31"
        assert result.insured_value == 1500000.0
        
        # Verify statistics updated
        assert ai_extractor.stats["total_requests"] == 1
        assert ai_extractor.stats["successful_requests"] == 1
        assert ai_extractor.stats["failed_requests"] == 0
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_empty_document(self, ai_extractor):
        """Test extraction with empty document text."""
        with pytest.raises(AIExtractorError) as exc_info:
            await ai_extractor.extract_policy_data("")
        
        assert "Document text cannot be empty" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_whitespace_only(self, ai_extractor):
        """Test extraction with whitespace-only document text."""
        with pytest.raises(AIExtractorError) as exc_info:
            await ai_extractor.extract_policy_data("   \n\t   ")
        
        assert "Document text cannot be empty" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_api_error(self, ai_extractor):
        """Test extraction with API error."""
        # Mock API to raise exception
        ai_extractor.model.generate_content = Mock(side_effect=Exception("API Error"))
        
        document_text = "Test document"
        
        with pytest.raises(AIAPIError) as exc_info:
            await ai_extractor.extract_policy_data(document_text)
        
        assert "AI extraction failed after" in str(exc_info.value)
        assert ai_extractor.stats["failed_requests"] == 1
        assert ai_extractor.stats["ai_extraction_failures"] == 1
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_timeout(self, ai_extractor):
        """Test extraction with timeout."""
        # Mock API to simulate timeout
        async def slow_generate():
            await asyncio.sleep(10)  # Longer than timeout
            return Mock()
        
        ai_extractor.model.generate_content = Mock(return_value=Mock())
        
        with patch('asyncio.wait_for', side_effect=asyncio.TimeoutError):
            document_text = "Test document"
            
            with pytest.raises(AIAPIError) as exc_info:
                await ai_extractor.extract_policy_data(document_text)
            
            assert "timed out" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_retry_logic(self, ai_extractor):
        """Test retry logic with eventual success."""
        call_count = 0
        
        def mock_generate_content(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:  # Fail first 2 attempts
                raise Exception("Temporary error")
            # Succeed on 3rd attempt
            response = Mock()
            response.text = json.dumps({
                "policy_number": "POL-001",
                "vessel_name": None,
                "policy_start_date": None,
                "policy_end_date": None,
                "insured_value": None
            })
            return response
        
        ai_extractor.model.generate_content = mock_generate_content
        
        document_text = "Test document"
        result = await ai_extractor.extract_policy_data(document_text)
        
        assert result.policy_number == "POL-001"
        assert call_count == 3  # Should have retried twice
        assert ai_extractor.stats["retry_attempts"] == 2
        assert ai_extractor.stats["successful_requests"] == 1
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_max_retries_exceeded(self, ai_extractor):
        """Test extraction when max retries are exceeded."""
        # Mock API to always fail
        ai_extractor.model.generate_content = Mock(side_effect=Exception("Persistent error"))
        
        document_text = "Test document"
        
        with pytest.raises(AIAPIError) as exc_info:
            await ai_extractor.extract_policy_data(document_text)
        
        assert "AI extraction failed after 3 attempts" in str(exc_info.value)
        assert ai_extractor.stats["retry_attempts"] == 2  # 2 retries for 3 total attempts
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_circuit_breaker_trip(self, ai_extractor):
        """Test circuit breaker functionality."""
        # Mock API to always fail
        ai_extractor.model.generate_content = Mock(side_effect=Exception("API Error"))
        
        document_text = "Test document"
        
        # Make enough failed requests to trip circuit breaker
        for _ in range(3):
            with pytest.raises(AIAPIError):
                await ai_extractor.extract_policy_data(document_text)
        
        # Next request should raise CircuitBreakerError
        with pytest.raises(AICircuitBreakerError):
            await ai_extractor.extract_policy_data(document_text)
        
        assert ai_extractor.stats["circuit_breaker_trips"] == 1

    # Response Parsing Tests
    
    def test_parse_ai_response_success(self, ai_extractor):
        """Test successful AI response parsing."""
        response_text = json.dumps({
            "policy_number": "POL-2024-001",
            "vessel_name": "Ocean Explorer",
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31",
            "insured_value": 1500000.0
        })
        
        result = ai_extractor._parse_ai_response(response_text)
        
        assert isinstance(result, ExtractedData)
        assert result.policy_number == "POL-2024-001"
        assert result.vessel_name == "Ocean Explorer"
        assert result.insured_value == 1500000.0
    
    def test_parse_ai_response_with_markdown(self, ai_extractor):
        """Test parsing AI response with markdown code blocks."""
        response_text = f"""```json
{json.dumps({
    "policy_number": "POL-001",
    "vessel_name": "Test Vessel",
    "policy_start_date": None,
    "policy_end_date": None,
    "insured_value": None
})}
```"""
        
        result = ai_extractor._parse_ai_response(response_text)
        
        assert result.policy_number == "POL-001"
        assert result.vessel_name == "Test Vessel"
    
    def test_parse_ai_response_invalid_json(self, ai_extractor):
        """Test parsing invalid JSON response."""
        response_text = "invalid json content"
        
        with pytest.raises(AIResponseError) as exc_info:
            ai_extractor._parse_ai_response(response_text)
        
        assert "Invalid JSON in AI response" in str(exc_info.value)
    
    def test_parse_ai_response_empty(self, ai_extractor):
        """Test parsing empty response."""
        with pytest.raises(AIResponseError) as exc_info:
            ai_extractor._parse_ai_response("")
        
        assert "Empty AI response received" in str(exc_info.value)
    
    def test_parse_ai_response_missing_fields(self, ai_extractor):
        """Test parsing response with missing fields."""
        response_text = json.dumps({
            "policy_number": "POL-001",
            # Missing other fields
        })
        
        result = ai_extractor._parse_ai_response(response_text)
        
        assert result.policy_number == "POL-001"
        assert result.vessel_name is None
        assert result.policy_start_date is None
        assert result.policy_end_date is None
        assert result.insured_value is None
    
    def test_parse_ai_response_unexpected_fields(self, ai_extractor):
        """Test parsing response with unexpected fields."""
        response_text = json.dumps({
            "policy_number": "POL-001",
            "vessel_name": "Test Vessel",
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31",
            "insured_value": 1000000.0,
            "unexpected_field": "should be ignored"
        })
        
        result = ai_extractor._parse_ai_response(response_text)
        
        assert result.policy_number == "POL-001"
        assert result.vessel_name == "Test Vessel"
        # Unexpected field should be ignored
        assert not hasattr(result, 'unexpected_field')
    
    def test_parse_ai_response_not_object(self, ai_extractor):
        """Test parsing response that's not a JSON object."""
        response_text = json.dumps(["array", "instead", "of", "object"])
        
        with pytest.raises(AIResponseError) as exc_info:
            ai_extractor._parse_ai_response(response_text)
        
        assert "AI response must be a JSON object" in str(exc_info.value)

    # Field Validation Tests
    
    def test_validate_extracted_fields_policy_number(self, ai_extractor):
        """Test policy number field validation."""
        # Valid policy number
        data = {"policy_number": "POL-2024-001"}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["policy_number"] == "POL-2024-001"
        
        # Empty string becomes None
        data = {"policy_number": ""}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["policy_number"] is None
        
        # Whitespace-only becomes None
        data = {"policy_number": "   "}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["policy_number"] is None
        
        # None stays None
        data = {"policy_number": None}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["policy_number"] is None
    
    def test_validate_extracted_fields_vessel_name(self, ai_extractor):
        """Test vessel name field validation."""
        # Valid vessel name
        data = {"vessel_name": "Ocean Explorer"}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["vessel_name"] == "Ocean Explorer"
        
        # Whitespace trimmed
        data = {"vessel_name": "  Ocean Explorer  "}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["vessel_name"] == "Ocean Explorer"
        
        # Empty becomes None
        data = {"vessel_name": ""}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["vessel_name"] is None
    
    def test_validate_extracted_fields_dates(self, ai_extractor):
        """Test date field validation."""
        # Valid dates
        data = {
            "policy_start_date": "2024-01-01",
            "policy_end_date": "2024-12-31"
        }
        result = ai_extractor._validate_extracted_fields(data)
        assert result["policy_start_date"] == "2024-01-01"
        assert result["policy_end_date"] == "2024-12-31"
        
        # Empty dates become None
        data = {
            "policy_start_date": "",
            "policy_end_date": "   "
        }
        result = ai_extractor._validate_extracted_fields(data)
        assert result["policy_start_date"] is None
        assert result["policy_end_date"] is None
    
    def test_validate_extracted_fields_insured_value(self, ai_extractor):
        """Test insured value field validation."""
        # Valid numeric value
        data = {"insured_value": 1500000.0}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["insured_value"] == 1500000.0
        
        # String numeric value
        data = {"insured_value": "1500000.50"}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["insured_value"] == 1500000.50
        
        # String with currency symbols
        data = {"insured_value": "$1,500,000.00"}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["insured_value"] == 1500000.0
        
        # Invalid string becomes None
        data = {"insured_value": "not a number"}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["insured_value"] is None
        
        # Negative value becomes None
        data = {"insured_value": -1000.0}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["insured_value"] is None
        
        # None stays None
        data = {"insured_value": None}
        result = ai_extractor._validate_extracted_fields(data)
        assert result["insured_value"] is None

    # Prompt Engineering Tests
    
    def test_create_extraction_prompt(self, ai_extractor):
        """Test extraction prompt creation."""
        document_text = "Sample insurance document text"
        
        prompt = ai_extractor._create_extraction_prompt(document_text)
        
        assert "expert insurance document parser" in prompt
        assert "POLICY_NUMBER" in prompt
        assert "VESSEL_NAME" in prompt
        assert "POLICY_START_DATE" in prompt
        assert "POLICY_END_DATE" in prompt
        assert "INSURED_VALUE" in prompt
        assert document_text in prompt
        assert "JSON" in prompt
    
    def test_create_extraction_prompt_with_special_characters(self, ai_extractor):
        """Test prompt creation with special characters in document."""
        document_text = "Policy with special chars: $1,000,000 & 50% coverage"
        
        prompt = ai_extractor._create_extraction_prompt(document_text)
        
        assert document_text in prompt
        # Should not break the prompt structure
        assert "JSON OUTPUT FORMAT" in prompt

    # Statistics and Info Tests
    
    def test_get_client_info(self, ai_extractor):
        """Test client information retrieval."""
        info = ai_extractor.get_client_info()
        
        assert "model_name" in info
        assert "timeout" in info
        assert "max_retries" in info
        assert "api_key_configured" in info
        assert "circuit_breaker_state" in info
        
        assert info["model_name"] == "gemini-1.5-flash"
        assert info["timeout"] == 5.0
        assert info["max_retries"] == 2
        assert info["api_key_configured"] is True
        assert info["circuit_breaker_state"] == "CLOSED"
    
    def test_get_statistics_initial(self, ai_extractor):
        """Test initial statistics."""
        stats = ai_extractor.get_statistics()
        
        assert stats["total_requests"] == 0
        assert stats["successful_requests"] == 0
        assert stats["failed_requests"] == 0
        assert stats["success_rate"] == 0.0
        assert stats["average_response_time"] == 0.0
    
    @pytest.mark.asyncio
    async def test_get_statistics_after_requests(self, ai_extractor, mock_ai_response):
        """Test statistics after making requests."""
        # Mock successful request
        ai_extractor.model.generate_content = Mock(return_value=mock_ai_response)
        
        await ai_extractor.extract_policy_data("Test document")
        
        stats = ai_extractor.get_statistics()
        
        assert stats["total_requests"] == 1
        assert stats["successful_requests"] == 1
        assert stats["failed_requests"] == 0
        assert stats["success_rate"] == 1.0
        assert stats["average_response_time"] > 0
    
    def test_reset_statistics(self, ai_extractor):
        """Test statistics reset functionality."""
        # Manually set some statistics
        ai_extractor.stats["total_requests"] = 10
        ai_extractor.stats["successful_requests"] = 8
        ai_extractor.stats["failed_requests"] = 2
        
        ai_extractor.reset_statistics()
        
        stats = ai_extractor.get_statistics()
        assert stats["total_requests"] == 0
        assert stats["successful_requests"] == 0
        assert stats["failed_requests"] == 0

    # Response Cleaning Tests
    
    def test_clean_ai_response_plain_json(self, ai_extractor):
        """Test cleaning plain JSON response."""
        response = '{"policy_number": "POL-001"}'
        
        cleaned = ai_extractor._clean_ai_response(response)
        
        assert cleaned == '{"policy_number": "POL-001"}'
    
    def test_clean_ai_response_with_markdown(self, ai_extractor):
        """Test cleaning response with markdown code blocks."""
        response = '```json\n{"policy_number": "POL-001"}\n```'
        
        cleaned = ai_extractor._clean_ai_response(response)
        
        assert cleaned == '{"policy_number": "POL-001"}'
    
    def test_clean_ai_response_with_prefix_text(self, ai_extractor):
        """Test cleaning response with prefix text."""
        response = 'Here is the extracted data:\n{"policy_number": "POL-001"}\nEnd of response'
        
        cleaned = ai_extractor._clean_ai_response(response)
        
        assert cleaned == '{"policy_number": "POL-001"}'
    
    def test_clean_ai_response_no_json_object(self, ai_extractor):
        """Test cleaning response with no JSON object."""
        response = 'No JSON object found in this response'
        
        with pytest.raises(AIResponseError) as exc_info:
            ai_extractor._clean_ai_response(response)
        
        assert "No valid JSON object found" in str(exc_info.value)

    # Edge Cases and Error Scenarios
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_with_partial_data(self, ai_extractor):
        """Test extraction with partial data response."""
        # Mock response with only some fields
        response = Mock()
        response.text = json.dumps({
            "policy_number": "POL-001",
            "vessel_name": None,
            "policy_start_date": None,
            "policy_end_date": None,
            "insured_value": None
        })
        
        ai_extractor.model.generate_content = Mock(return_value=response)
        
        result = await ai_extractor.extract_policy_data("Test document")
        
        assert result.policy_number == "POL-001"
        assert result.vessel_name is None
        assert result.policy_start_date is None
        assert result.policy_end_date is None
        assert result.insured_value is None
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_no_response_object(self, ai_extractor):
        """Test extraction when no response object is returned."""
        ai_extractor.model.generate_content = Mock(return_value=None)
        
        with pytest.raises(AIAPIError) as exc_info:
            await ai_extractor.extract_policy_data("Test document")
        
        assert "No response object received" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_extract_policy_data_empty_response_text(self, ai_extractor):
        """Test extraction when response has empty text."""
        response = Mock()
        response.text = ""
        
        ai_extractor.model.generate_content = Mock(return_value=response)
        
        with pytest.raises(AIAPIError) as exc_info:
            await ai_extractor.extract_policy_data("Test document")
        
        assert "Empty response text" in str(exc_info.value)
    
    def test_update_average_response_time(self, ai_extractor):
        """Test average response time calculation."""
        # First request
        ai_extractor.stats["successful_requests"] = 1
        ai_extractor._update_average_response_time(2.0)
        assert ai_extractor.stats["average_response_time"] == 2.0
        
        # Second request
        ai_extractor.stats["successful_requests"] = 2
        ai_extractor._update_average_response_time(4.0)
        assert ai_extractor.stats["average_response_time"] == 3.0  # (2.0 + 4.0) / 2
        
        # Third request
        ai_extractor.stats["successful_requests"] = 3
        ai_extractor._update_average_response_time(3.0)
        assert ai_extractor.stats["average_response_time"] == 3.0  # (3.0 * 2 + 3.0) / 3