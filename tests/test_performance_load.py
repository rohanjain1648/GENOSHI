"""
Performance and load testing for the Insurance Document Validation API.

This module tests API response times, concurrent request handling,
memory usage, and AI API rate limiting behavior.
"""

import pytest
import time
import asyncio
import threading
import psutil
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock

from main import app
from app.models import ExtractedData, ValidationResult, ValidationResponse


class TestPerformanceMetrics:
    """Test suite for API performance metrics."""
    
    @pytest.fixture
    def client(self):
        """Create test client for performance testing."""
        return TestClient(app)
    
    @pytest.fixture
    def sample_document_content(self):
        """Load sample document for performance testing."""
        sample_file = Path("sample_document_pass.txt")
        if sample_file.exists():
            return sample_file.read_text()
        else:
            # Fallback content for testing
            return """
            MARINE INSURANCE CERTIFICATE
            Policy Number: PERF-TEST-001
            Vessel Name: Ocean Explorer
            Policy Period: From January 1, 2024 to December 31, 2024
            Sum Insured: USD $1,500,000.00
            """
    
    @pytest.mark.performance
    def test_api_response_time_under_normal_load(self, client, sample_document_content):
        """
        Measure API response times under normal load.
        
        Requirements: 1.1, 2.3
        """
        response_times = []
        num_requests = 10
        
        with patch('main.document_service') as mock_service:
            # Mock successful response for consistent timing
            mock_response = ValidationResponse(
                extracted_data=ExtractedData(
                    policy_number="PERF-TEST-001",
                    vessel_name="Ocean Explorer",
                    policy_start_date="2024-01-01",
                    policy_end_date="2024-12-31",
                    insured_value=1500000.0
                ),
                validation_results=[
                    ValidationResult(
                        rule="Performance Test",
                        status="PASS",
                        message="Performance test validation"
                    )
                ]
            )
            mock_service.process_document = AsyncMock(return_value=mock_response)
            
            # Measure response times for multiple requests
            for i in range(num_requests):
                start_time = time.time()
                
                request_data = {"document_text": sample_document_content}
                response = client.post("/validate", json=request_data)
                
                end_time = time.time()
                response_time = end_time - start_time
                
                assert response.status_code == 200, f"Request {i} failed with status {response.status_code}"
                response_times.append(response_time)
                
                print(f"Request {i+1}: {response_time:.3f}s")
        
        # Calculate statistics
        avg_response_time = sum(response_times) / len(response_times)
        max_response_time = max(response_times)
        min_response_time = min(response_times)
        
        # Sort for percentile calculation
        sorted_times = sorted(response_times)
        p95_response_time = sorted_times[int(0.95 * len(sorted_times))]
        
        print(f"Performance Statistics:")
        print(f"  Average: {avg_response_time:.3f}s")
        print(f"  Min: {min_response_time:.3f}s")
        print(f"  Max: {max_response_time:.3f}s")
        print(f"  95th percentile: {p95_response_time:.3f}s")
        
        # Performance assertions based on requirements
        assert avg_response_time < 3.0, f"Average response time {avg_response_time:.3f}s exceeds 3s threshold"
        assert p95_response_time < 5.0, f"95th percentile {p95_response_time:.3f}s exceeds 5s threshold"
        assert max_response_time < 10.0, f"Max response time {max_response_time:.3f}s exceeds 10s threshold"
    
    @pytest.mark.performance
    def test_concurrent_request_handling_capabilities(self, client, sample_document_content):
        """
        Test concurrent request handling capabilities.
        
        Requirements: 1.1, 2.3
        """
        num_concurrent_requests = 5
        max_workers = 5
        
        with patch('main.document_service') as mock_service:
            # Mock successful response
            mock_response = ValidationResponse(
                extracted_data=ExtractedData(
                    policy_number="CONCURRENT-TEST",
                    vessel_name="Ocean Explorer",
                    policy_start_date="2024-01-01",
                    policy_end_date="2024-12-31",
                    insured_value=1500000.0
                ),
                validation_results=[
                    ValidationResult(
                        rule="Concurrent Test",
                        status="PASS",
                        message="Concurrent request test"
                    )
                ]
            )
            mock_service.process_document = AsyncMock(return_value=mock_response)
            
            def make_request(request_id):
                """Make a single API request and return timing info."""
                start_time = time.time()
                
                request_data = {"document_text": f"{sample_document_content} Request ID: {request_id}"}
                response = client.post("/validate", json=request_data)
                
                end_time = time.time()
                response_time = end_time - start_time
                
                return {
                    'request_id': request_id,
                    'status_code': response.status_code,
                    'response_time': response_time,
                    'success': response.status_code == 200
                }
            
            # Execute concurrent requests
            start_time = time.time()
            
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # Submit all requests
                futures = [
                    executor.submit(make_request, i) 
                    for i in range(num_concurrent_requests)
                ]
                
                # Collect results
                results = []
                for future in as_completed(futures):
                    result = future.result()
                    results.append(result)
            
            total_time = time.time() - start_time
            
            # Analyze results
            successful_requests = [r for r in results if r['success']]
            failed_requests = [r for r in results if not r['success']]
            
            response_times = [r['response_time'] for r in successful_requests]
            avg_concurrent_response_time = sum(response_times) / len(response_times) if response_times else 0
            
            print(f"Concurrent Request Results:")
            print(f"  Total requests: {num_concurrent_requests}")
            print(f"  Successful: {len(successful_requests)}")
            print(f"  Failed: {len(failed_requests)}")
            print(f"  Total execution time: {total_time:.3f}s")
            print(f"  Average response time: {avg_concurrent_response_time:.3f}s")
            
            # Assertions
            assert len(successful_requests) == num_concurrent_requests, \
                f"Expected {num_concurrent_requests} successful requests, got {len(successful_requests)}"
            
            assert total_time < 15.0, \
                f"Total concurrent execution time {total_time:.3f}s exceeds 15s threshold"
            
            assert avg_concurrent_response_time < 5.0, \
                f"Average concurrent response time {avg_concurrent_response_time:.3f}s exceeds 5s threshold"
            
            # Verify no request took excessively long
            max_concurrent_time = max(response_times) if response_times else 0
            assert max_concurrent_time < 10.0, \
                f"Slowest concurrent request {max_concurrent_time:.3f}s exceeds 10s threshold"
    
    @pytest.mark.performance
    def test_memory_usage_and_resource_cleanup(self, client, sample_document_content):
        """
        Validate memory usage and resource cleanup.
        
        Requirements: 1.1, 2.3
        """
        # Get initial memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        print(f"Initial memory usage: {initial_memory:.2f} MB")
        
        with patch('main.document_service') as mock_service:
            # Mock response
            mock_response = ValidationResponse(
                extracted_data=ExtractedData(
                    policy_number="MEMORY-TEST",
                    vessel_name="Ocean Explorer",
                    policy_start_date="2024-01-01",
                    policy_end_date="2024-12-31",
                    insured_value=1500000.0
                ),
                validation_results=[
                    ValidationResult(
                        rule="Memory Test",
                        status="PASS",
                        message="Memory usage test"
                    )
                ]
            )
            mock_service.process_document = AsyncMock(return_value=mock_response)
            
            # Make multiple requests to test memory usage
            num_requests = 20
            memory_measurements = []
            
            for i in range(num_requests):
                request_data = {"document_text": sample_document_content}
                response = client.post("/validate", json=request_data)
                
                assert response.status_code == 200, f"Request {i} failed"
                
                # Measure memory every 5 requests
                if i % 5 == 0:
                    current_memory = process.memory_info().rss / 1024 / 1024  # MB
                    memory_measurements.append(current_memory)
                    print(f"Memory after {i+1} requests: {current_memory:.2f} MB")
        
        # Final memory measurement
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        print(f"Final memory usage: {final_memory:.2f} MB")
        print(f"Memory increase: {memory_increase:.2f} MB")
        
        # Memory usage assertions
        # Allow reasonable memory increase but detect memory leaks
        max_acceptable_increase = 50  # MB
        assert memory_increase < max_acceptable_increase, \
            f"Memory increase {memory_increase:.2f} MB exceeds {max_acceptable_increase} MB threshold"
        
        # Check for consistent memory growth (potential leak)
        if len(memory_measurements) >= 3:
            # Calculate trend - should not be consistently increasing
            increases = [
                memory_measurements[i] - memory_measurements[i-1] 
                for i in range(1, len(memory_measurements))
            ]
            avg_increase_per_batch = sum(increases) / len(increases)
            
            print(f"Average memory increase per batch: {avg_increase_per_batch:.2f} MB")
            
            # Should not have consistent large increases (indicating leak)
            assert avg_increase_per_batch < 5.0, \
                f"Consistent memory increase {avg_increase_per_batch:.2f} MB suggests memory leak"
    
    @pytest.mark.performance
    def test_ai_api_rate_limiting_handling(self, client, sample_document_content):
        """
        Ensure AI API rate limiting is handled properly.
        
        Requirements: 1.1, 2.3
        """
        from app.ai_extractor import AIAPIError, AICircuitBreakerError
        
        # Test rate limiting simulation
        rate_limit_responses = []
        
        with patch('main.document_service') as mock_service:
            # Simulate rate limiting scenarios
            call_count = 0
            
            async def mock_process_with_rate_limit(document_text, request_id=None):
                nonlocal call_count
                call_count += 1
                
                # Simulate rate limiting on every 3rd call
                if call_count % 3 == 0:
                    # Simulate rate limit error that should be handled gracefully
                    raise AIAPIError("Rate limit exceeded")
                
                # Normal successful response
                return ValidationResponse(
                    extracted_data=ExtractedData(
                        policy_number="RATE-LIMIT-TEST",
                        vessel_name="Ocean Explorer",
                        policy_start_date="2024-01-01",
                        policy_end_date="2024-12-31",
                        insured_value=1500000.0
                    ),
                    validation_results=[
                        ValidationResult(
                            rule="Rate Limit Test",
                            status="PASS",
                            message="Rate limiting test"
                        )
                    ]
                )
            
            mock_service.process_document = mock_process_with_rate_limit
            
            # Make requests that will trigger rate limiting
            num_requests = 9  # Will trigger rate limiting 3 times
            successful_requests = 0
            rate_limited_requests = 0
            
            for i in range(num_requests):
                request_data = {"document_text": f"{sample_document_content} Request {i}"}
                
                try:
                    response = client.post("/validate", json=request_data)
                    
                    if response.status_code == 200:
                        successful_requests += 1
                        rate_limit_responses.append({
                            'request_id': i,
                            'status': 'success',
                            'status_code': response.status_code
                        })
                    elif response.status_code == 429:  # Too Many Requests
                        rate_limited_requests += 1
                        rate_limit_responses.append({
                            'request_id': i,
                            'status': 'rate_limited',
                            'status_code': response.status_code
                        })
                    else:
                        # Other error
                        rate_limit_responses.append({
                            'request_id': i,
                            'status': 'error',
                            'status_code': response.status_code
                        })
                
                except Exception as e:
                    rate_limit_responses.append({
                        'request_id': i,
                        'status': 'exception',
                        'error': str(e)
                    })
                
                # Small delay between requests
                time.sleep(0.1)
            
            print(f"Rate Limiting Test Results:")
            print(f"  Total requests: {num_requests}")
            print(f"  Successful: {successful_requests}")
            print(f"  Rate limited: {rate_limited_requests}")
            
            # Verify the system handles rate limiting gracefully
            # At least some requests should succeed
            assert successful_requests > 0, "No requests succeeded - rate limiting may be too aggressive"
            
            # The system should handle rate limiting without crashing
            total_handled = successful_requests + rate_limited_requests
            assert total_handled > 0, "System did not handle any requests properly"
            
            print("Rate limiting handling test completed successfully")
    
    @pytest.mark.performance
    def test_large_document_processing_performance(self, client):
        """
        Test performance with large documents.
        
        Requirements: 1.1, 2.3
        """
        # Create a large document (near the size limit)
        base_content = """
        MARINE INSURANCE CERTIFICATE
        Policy Number: LARGE-DOC-TEST-001
        Vessel Name: Ocean Explorer
        Policy Period: From January 1, 2024 to December 31, 2024
        Sum Insured: USD $5,000,000.00
        
        DETAILED COVERAGE INFORMATION:
        """
        
        # Add repetitive content to make it large
        additional_content = "This is additional coverage detail information. " * 1000
        large_document = base_content + additional_content
        
        print(f"Large document size: {len(large_document)} characters")
        
        with patch('main.document_service') as mock_service:
            # Mock response for large document
            mock_response = ValidationResponse(
                extracted_data=ExtractedData(
                    policy_number="LARGE-DOC-TEST-001",
                    vessel_name="Ocean Explorer",
                    policy_start_date="2024-01-01",
                    policy_end_date="2024-12-31",
                    insured_value=5000000.0
                ),
                validation_results=[
                    ValidationResult(
                        rule="Large Document Test",
                        status="PASS",
                        message="Large document processing test"
                    )
                ]
            )
            mock_service.process_document = AsyncMock(return_value=mock_response)
            
            # Test processing time for large document
            start_time = time.time()
            
            request_data = {"document_text": large_document}
            response = client.post("/validate", json=request_data)
            
            end_time = time.time()
            processing_time = end_time - start_time
            
            print(f"Large document processing time: {processing_time:.3f}s")
            
            # Verify successful processing
            assert response.status_code == 200, f"Large document processing failed: {response.status_code}"
            
            # Performance assertion for large documents
            assert processing_time < 15.0, \
                f"Large document processing time {processing_time:.3f}s exceeds 15s threshold"
            
            # Verify response structure
            data = response.json()
            assert "extracted_data" in data
            assert "validation_results" in data


class TestLoadTesting:
    """Test suite for load testing scenarios."""
    
    @pytest.fixture
    def client(self):
        """Create test client for load testing."""
        return TestClient(app)
    
    @pytest.mark.load
    def test_sustained_load_performance(self, client):
        """
        Test performance under sustained load.
        
        Requirements: 1.1, 2.3
        """
        num_requests = 50
        duration_seconds = 30
        
        with patch('main.document_service') as mock_service:
            # Mock response
            mock_response = ValidationResponse(
                extracted_data=ExtractedData(
                    policy_number="LOAD-TEST",
                    vessel_name="Ocean Explorer",
                    policy_start_date="2024-01-01",
                    policy_end_date="2024-12-31",
                    insured_value=1500000.0
                ),
                validation_results=[
                    ValidationResult(
                        rule="Load Test",
                        status="PASS",
                        message="Sustained load test"
                    )
                ]
            )
            mock_service.process_document = AsyncMock(return_value=mock_response)
            
            # Sustained load test
            start_time = time.time()
            end_time = start_time + duration_seconds
            
            completed_requests = 0
            failed_requests = 0
            response_times = []
            
            while time.time() < end_time and completed_requests < num_requests:
                request_start = time.time()
                
                request_data = {
                    "document_text": f"Load test document {completed_requests}"
                }
                
                try:
                    response = client.post("/validate", json=request_data)
                    request_end = time.time()
                    
                    if response.status_code == 200:
                        completed_requests += 1
                        response_times.append(request_end - request_start)
                    else:
                        failed_requests += 1
                
                except Exception as e:
                    failed_requests += 1
                    print(f"Request failed with exception: {e}")
                
                # Small delay to prevent overwhelming
                time.sleep(0.1)
            
            total_duration = time.time() - start_time
            
            # Calculate statistics
            if response_times:
                avg_response_time = sum(response_times) / len(response_times)
                max_response_time = max(response_times)
                requests_per_second = completed_requests / total_duration
            else:
                avg_response_time = 0
                max_response_time = 0
                requests_per_second = 0
            
            print(f"Sustained Load Test Results:")
            print(f"  Duration: {total_duration:.2f}s")
            print(f"  Completed requests: {completed_requests}")
            print(f"  Failed requests: {failed_requests}")
            print(f"  Requests per second: {requests_per_second:.2f}")
            print(f"  Average response time: {avg_response_time:.3f}s")
            print(f"  Max response time: {max_response_time:.3f}s")
            
            # Performance assertions
            assert completed_requests > 0, "No requests completed successfully"
            assert requests_per_second > 1.0, f"Throughput {requests_per_second:.2f} RPS is too low"
            
            if response_times:
                assert avg_response_time < 5.0, \
                    f"Average response time {avg_response_time:.3f}s under load exceeds 5s"
                assert max_response_time < 15.0, \
                    f"Max response time {max_response_time:.3f}s under load exceeds 15s"
            
            # Failure rate should be acceptable
            failure_rate = failed_requests / (completed_requests + failed_requests) if (completed_requests + failed_requests) > 0 else 0
            assert failure_rate < 0.1, f"Failure rate {failure_rate:.2%} exceeds 10% threshold"


if __name__ == "__main__":
    # Allow running this test file directly
    pytest.main([__file__, "-v", "-m", "performance"])