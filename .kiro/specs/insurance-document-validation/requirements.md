# Requirements Document

## Introduction

This document outlines the requirements for an Insurance Document Validation System - a Python microservice built with FastAPI that automates the validation of complex insurance documents using AI. The system extracts key information from raw document text using generative AI and applies business validation rules to ensure data integrity and compliance.

## Requirements

### Requirement 1

**User Story:** As an insurance processor, I want to submit raw insurance document text to an API endpoint, so that I can automatically extract and validate key policy information without manual processing.

#### Acceptance Criteria

1. WHEN a POST request is made to /validate THEN the system SHALL accept a JSON payload containing raw document text
2. WHEN the API receives valid document text THEN the system SHALL return a structured JSON response with extracted data and validation results
3. WHEN the API receives invalid input THEN the system SHALL return appropriate HTTP error codes with descriptive messages

### Requirement 2

**User Story:** As an insurance processor, I want the system to extract specific policy fields from document text using AI, so that I can obtain structured data from unstructured documents.

#### Acceptance Criteria

1. WHEN document text is processed THEN the system SHALL use a generative AI model (Gemini API) to extract policy_number, vessel_name, policy_start_date, policy_end_date, and insured_value
2. WHEN calling the AI model THEN the system SHALL use structured JSON output mode to ensure reliable parsing
3. WHEN the AI extraction fails THEN the system SHALL handle errors gracefully and return appropriate error responses
4. WHEN using the AI API THEN the system SHALL manage API keys securely through environment variables

### Requirement 3

**User Story:** As an insurance processor, I want the system to validate extracted policy data against business rules, so that I can ensure policy compliance and data integrity.

#### Acceptance Criteria

1. WHEN validating dates THEN the system SHALL verify that policy_end_date is after policy_start_date
2. WHEN validating insured value THEN the system SHALL verify that insured_value is a positive number greater than zero
3. WHEN validating vessel names THEN the system SHALL verify that vessel_name exists in the approved vessels list from valid_vessels.json
4. WHEN validating completeness THEN the system SHALL verify that policy_number is not null or empty
5. WHEN validation rules are applied THEN the system SHALL return detailed results for each rule with PASS/FAIL status and descriptive messages

### Requirement 4

**User Story:** As a developer, I want the API to use strict data models, so that I can ensure type safety and consistent data structures.

#### Acceptance Criteria

1. WHEN defining API contracts THEN the system SHALL use Pydantic models for request and response validation
2. WHEN processing data THEN the system SHALL enforce strict typing for all extracted fields
3. WHEN returning responses THEN the system SHALL follow the specified JSON structure with extracted_data and validation_results sections

### Requirement 5

**User Story:** As a system administrator, I want the application to be properly structured and maintainable, so that I can deploy and maintain it effectively.

#### Acceptance Criteria

1. WHEN organizing code THEN the system SHALL separate concerns into logical modules (main.py, validation.py, models.py, ai_extractor.py)
2. WHEN handling errors THEN the system SHALL implement proper exception handling for AI API failures and validation errors
3. WHEN configuring the application THEN the system SHALL use environment variables for sensitive configuration like API keys
4. WHEN documenting the system THEN the system SHALL include clear setup and usage instructions

### Requirement 6

**User Story:** As a quality assurance engineer, I want the system to be thoroughly tested, so that I can ensure reliability and correctness.

#### Acceptance Criteria

1. WHEN testing validation logic THEN the system SHALL include unit tests for all validation rules
2. WHEN testing API endpoints THEN the system SHALL include integration tests with mocked AI responses
3. WHEN running tests THEN the system SHALL achieve comprehensive coverage of core functionality
4. WHEN testing edge cases THEN the system SHALL handle malformed input, AI failures, and missing data gracefully

### Requirement 7

**User Story:** As a DevOps engineer, I want the application to be containerized, so that I can deploy it consistently across environments.

#### Acceptance Criteria

1. WHEN containerizing the application THEN the system SHALL include a Dockerfile for building container images
2. WHEN running in containers THEN the system SHALL properly handle environment variable configuration
3. WHEN deploying THEN the system SHALL include all necessary dependencies and configurations