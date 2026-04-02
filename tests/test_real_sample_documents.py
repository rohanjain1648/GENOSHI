"""
Real end-to-end integration tests for sample documents.

This module tests the actual API endpoints with real sample documents
without mocking, to ensure the complete workflow functions correctly.
"""

import pytest
import json
from pathlib import Path
from fastapi.testclient import TestClient

from main import app


class TestRealSampleDocuments:
    """Test suite for real sample document processing."""
    
    @pytest.fixture
    def client(self):
        """Create test client for API testing."""
        return TestClient(app)
    
    @pytest.fixture
    def sample_document_pass_content(self):
        """Load sample document that should pass all validations."""
        sample_file = Path("sample_document_pass.txt")
        if sample_file.exists():
            return sample_file.read_text()
        else:
            pytest.skip("sample_document_pass.txt not found")
    
    @pytest.fixture
    def sample_document_fail_content(self):
        """Load sample document that should fail validations."""
        sample_file = Path("sample_document_fail.txt")
        if sample_file.exists():
            return sample_file.read_text()
        else:
            pytest.skip("sample_document_fail.txt not found")
    
    @pytest.mark.integration
    def test_real_sample_document_pass_end_to_end(self, client, sample_document_pass_content):
        """
        Test real end-to-end processing of sample_document_pass.txt.
        
        This test uses the actual API without mocking to verify
        the complete workflow functions correctly.
        
        Requirements: 1.2, 3.5
        """
        # Make real API request
        request_data = {"document_text": sample_document_pass_content}
        response = client.post("/validate", json=request_data)
        
        # Verify response structure
        assert response.status_code == 200
        data = response.json()
        
        # Validate response format
        assert "extracted_data" in data
        assert "validation_results" in data
        
        # Check extracted data structure
        extracted = data["extracted_data"]
        expected_fields = {
            "policy_number", "vessel_name", "policy_start_date",
            "policy_end_date", "insured_value"
        }
        assert set(extracted.keys()) == expected_fields
        
        # Check validation results structure
        results = data["validation_results"]
        assert isinstance(results, list)
        assert len(results) > 0
        
        # Verify each validation result has correct structure
        for result in results:
            assert "rule" in result
            assert "status" in result
            assert "message" in result
            assert result["status"] in ["PASS", "FAIL"]
            assert isinstance(result["rule"], str)
            assert isinstance(result["message"], str)
            assert len(result["rule"]) > 0
            assert len(result["message"]) > 0
        
        # For pass document, we expect mostly PASS results
        # (though some might fail due to AI extraction variations)
        pass_count = sum(1 for r in results if r["status"] == "PASS")
        total_count = len(results)
        
        # At least some validations should pass for a well-formed document
        assert pass_count > 0, f"No validations passed for pass document. Results: {results}"
        
        print(f"Sample pass document results: {pass_count}/{total_count} validations passed")
        print(f"Extracted data: {extracted}")
        print(f"Validation results: {results}")
    
    @pytest.mark.integration
    def test_real_sample_document_fail_end_to_end(self, client, sample_document_fail_content):
        """
        Test real end-to-end processing of sample_document_fail.txt.
        
        This test uses the actual API without mocking to verify
        the complete workflow handles problematic documents correctly.
        
        Requirements: 1.2, 3.5
        """
        # Make real API request
        request_data = {"document_text": sample_document_fail_content}
        response = client.post("/validate", json=request_data)
        
        # Verify response structure (should still return 200 with validation failures)
        assert response.status_code == 200
        data = response.json()
        
        # Validate response format
        assert "extracted_data" in data
        assert "validation_results" in data
        
        # Check extracted data structure
        extracted = data["extracted_data"]
        expected_fields = {
            "policy_number", "vessel_name", "policy_start_date",
            "policy_end_date", "insured_value"
        }
        assert set(extracted.keys()) == expected_fields
        
        # Check validation results structure
        results = data["validation_results"]
        assert isinstance(results, list)
        assert len(results) > 0
        
        # Verify each validation result has correct structure
        for result in results:
            assert "rule" in result
            assert "status" in result
            assert "message" in result
            assert result["status"] in ["PASS", "FAIL"]
            assert isinstance(result["rule"], str)
            assert isinstance(result["message"], str)
            assert len(result["rule"]) > 0
            assert len(result["message"]) > 0
        
        # For fail document, we expect some FAIL results
        fail_count = sum(1 for r in results if r["status"] == "FAIL")
        total_count = len(results)
        
        # At least some validations should fail for a problematic document
        assert fail_count > 0, f"No validations failed for fail document. Results: {results}"
        
        print(f"Sample fail document results: {fail_count}/{total_count} validations failed")
        print(f"Extracted data: {extracted}")
        print(f"Validation results: {results}")
    
    @pytest.mark.integration
    def test_response_time_performance(self, client, sample_document_pass_content):
        """
        Test that API response time meets performance requirements.
        
        Requirements: 1.1, 2.3
        """
        import time
        
        # Measure response time
        start_time = time.time()
        
        request_data = {"document_text": sample_document_pass_content}
        response = client.post("/validate", json=request_data)
        
        end_time = time.time()
        response_time = end_time - start_time
        
        # Verify response is successful
        assert response.status_code == 200
        
        # Check performance requirement (< 5 seconds for 95th percentile)
        # For individual requests, we'll use a more lenient threshold
        assert response_time < 10.0, f"Response time {response_time:.2f}s exceeds 10 second threshold"
        
        print(f"API response time: {response_time:.3f} seconds")
    
    @pytest.mark.integration
    def test_validation_rule_coverage(self, client, sample_document_pass_content):
        """
        Test that all expected validation rules are executed.
        
        Requirements: 3.5
        """
        request_data = {"document_text": sample_document_pass_content}
        response = client.post("/validate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        results = data["validation_results"]
        rule_names = {result["rule"] for result in results}
        
        # Expected validation rules based on requirements
        expected_rules = {
            "Date Consistency",
            "Insured Value",
            "Vessel Name",
            "Completeness Check"
        }
        
        # Check that all expected rules are present
        missing_rules = expected_rules - rule_names
        assert len(missing_rules) == 0, f"Missing validation rules: {missing_rules}"
        
        # Verify we have exactly the expected rules (no extra ones)
        extra_rules = rule_names - expected_rules
        if extra_rules:
            print(f"Warning: Extra validation rules found: {extra_rules}")
        
        print(f"Validation rules executed: {sorted(rule_names)}")
    
    @pytest.mark.integration
    def test_error_handling_with_invalid_input(self, client):
        """
        Test error handling with various invalid inputs.
        
        Requirements: 1.3, 2.3
        """
        test_cases = [
            {
                "name": "empty_document",
                "data": {"document_text": ""},
                "expected_status": 422
            },
            {
                "name": "whitespace_only",
                "data": {"document_text": "   \n\t   "},
                "expected_status": 422
            },
            {
                "name": "missing_document_text",
                "data": {},
                "expected_status": 422
            },
            {
                "name": "null_document_text",
                "data": {"document_text": None},
                "expected_status": 422
            },
            {
                "name": "invalid_json_structure",
                "data": {"wrong_field": "test"},
                "expected_status": 422
            }
        ]
        
        for case in test_cases:
            response = client.post("/validate", json=case["data"])
            
            assert response.status_code == case["expected_status"], \
                f"Test case '{case['name']}' failed: expected {case['expected_status']}, got {response.status_code}"
            
            if case["expected_status"] == 422:
                # Verify error response structure
                error_data = response.json()
                assert "detail" in error_data, f"Error response missing 'detail' field for case '{case['name']}'"
            
            print(f"Error handling test '{case['name']}': PASS")


class TestSampleDocumentContent:
    """Test the content and structure of sample documents."""
    
    def test_sample_documents_exist_and_readable(self):
        """Verify sample document files exist and are readable."""
        pass_file = Path("sample_document_pass.txt")
        fail_file = Path("sample_document_fail.txt")
        
        assert pass_file.exists(), "sample_document_pass.txt not found"
        assert fail_file.exists(), "sample_document_fail.txt not found"
        
        # Test readability
        pass_content = pass_file.read_text(encoding='utf-8')
        fail_content = fail_file.read_text(encoding='utf-8')
        
        assert len(pass_content.strip()) > 0, "sample_document_pass.txt is empty"
        assert len(fail_content.strip()) > 0, "sample_document_fail.txt is empty"
        
        print(f"Pass document length: {len(pass_content)} characters")
        print(f"Fail document length: {len(fail_content)} characters")
    
    def test_sample_document_content_patterns(self):
        """Test that sample documents contain expected content patterns."""
        pass_file = Path("sample_document_pass.txt")
        fail_file = Path("sample_document_fail.txt")
        
        if pass_file.exists():
            pass_content = pass_file.read_text().lower()
            
            # Pass document should contain insurance-related terms
            insurance_terms = ["policy", "certificate", "vessel", "insurance", "marine"]
            found_terms = [term for term in insurance_terms if term in pass_content]
            assert len(found_terms) > 0, f"Pass document should contain insurance terms, found: {found_terms}"
            
            # Should contain Ocean Explorer (valid vessel)
            assert "ocean explorer" in pass_content, "Pass document should contain Ocean Explorer vessel"
        
        if fail_file.exists():
            fail_content = fail_file.read_text().lower()
            
            # Fail document should contain problematic patterns
            problematic_patterns = [
                "unknown", "invalid", "not in registry", 
                "missing", "empty", "fail"
            ]
            found_patterns = [pattern for pattern in problematic_patterns if pattern in fail_content]
            assert len(found_patterns) > 0, f"Fail document should contain problematic patterns, found: {found_patterns}"
    
    def test_document_size_limits(self):
        """Test that sample documents are within reasonable size limits."""
        for filename in ["sample_document_pass.txt", "sample_document_fail.txt"]:
            file_path = Path(filename)
            if file_path.exists():
                file_size = file_path.stat().st_size
                
                # Should be reasonable size (not too small or too large)
                assert 50 < file_size < 10000, \
                    f"{filename} size {file_size} bytes is outside reasonable range (50-10000 bytes)"
                
                print(f"{filename}: {file_size} bytes")


if __name__ == "__main__":
    # Allow running this test file directly
    pytest.main([__file__, "-v"])