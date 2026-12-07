from unittest.mock import MagicMock, patch

import pytest

from backend.ml_models.generators.suggestion_generator import SuggestionGenerator


@pytest.fixture
def generator():
    # Make sure we initialize without actual key to hit mock block initially
    with patch("backend.ml_models.generators.suggestion_generator.settings") as mock_settings:
        mock_settings.GOOGLE_API_KEY = None
        mock_settings.GOOGLE_MODEL_NAME = "gemini-pro"
        return SuggestionGenerator()

@pytest.mark.asyncio
async def test_call_gemini_mock(generator):
    response = await generator._call_gemini("test structured suggestion in JSON format")
    assert "suggestion" in response
    assert "explanation" in response
    assert "confidence" in response

@pytest.mark.asyncio
async def test_generate_suggestion_async(generator):
    issue = {"line": 10, "type": "bug", "message": "SQL Injection", "severity": "high"}
    response = await generator.generate_suggestion_async("db.execute(query)", issue, "python")
    assert "suggestion" in response
    assert "explanation" in response
    assert isinstance(response["confidence"], float)

@pytest.mark.asyncio
async def test_generate_alternative_fix_async(generator):
    response = await generator.generate_alternative_fix_async("db.execute(query)", "SQL Injection", "python")
    assert "def process_user_data" in response

@pytest.mark.asyncio
async def test_generate_general_review_async(generator):
    issues = [{"message": "SQL Injection"}]
    response = await generator.generate_general_review_async("db.execute(query)", issues, "python")
    # Without an API key the output must be clearly labelled demo text,
    # never presented as a real AI review.
    assert "Demo mode" in response
    assert "not an analysis of your code" in response

@pytest.mark.asyncio
async def test_generate_architectural_hypothesis(generator):
    response = await generator.generate_architectural_hypothesis("Problem Statement: High Coupling", "code")
    assert "Strategy pattern" in response

@pytest.mark.asyncio
async def test_generate_auto_fix_async(generator):
    # This will return the mock text directly, so diff block might just be the raw text
    issues = [{"line": 10, "message": "SQL Injection"}]
    response = await generator.generate_auto_fix_async("code", issues, "python", "file.py")
    assert response["file_path"] == "file.py"
    assert "Demo fix" in response["diff"]

@pytest.mark.asyncio
async def test_call_gemini_httpx_success():
    with patch("backend.ml_models.generators.suggestion_generator.settings") as mock_settings:
        mock_settings.GOOGLE_API_KEY = "valid-key-123"
        mock_settings.GOOGLE_MODEL_NAME = "gemini-pro"
        gen = SuggestionGenerator()
        gen.api_key = "valid-key-123"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Gemini response"}
                        ]
                    }
                }
            ]
        }
        
        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await gen._call_gemini("test prompt")
            assert result == "Gemini response"

@pytest.mark.asyncio
async def test_call_gemini_httpx_failure():
    with patch("backend.ml_models.generators.suggestion_generator.settings") as mock_settings:
        mock_settings.GOOGLE_API_KEY = "valid-key-123"
        mock_settings.GOOGLE_MODEL_NAME = "gemini-pro"
        gen = SuggestionGenerator()
        gen.gemini_key = "valid-key-123"

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Server Error"
        
        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await gen._call_gemini("test structured suggestion in JSON format")
            # Should fallback to mock
            assert "suggestion" in result


@pytest.mark.asyncio
async def test_call_groq_httpx_success():
    with patch("backend.ml_models.generators.suggestion_generator.settings") as mock_settings:
        mock_settings.LLM_PROVIDER = "groq"
        mock_settings.GROQ_API_KEY = "groq-key-123"
        mock_settings.GROQ_MODEL_NAME = "llama-3.3-70b-versatile"
        gen = SuggestionGenerator()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": "Groq response"
                    }
                }
            ]
        }
        
        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await gen._call_gemini("test prompt")
            assert result == "Groq response"


@pytest.mark.asyncio
async def test_call_groq_httpx_failure():
    with patch("backend.ml_models.generators.suggestion_generator.settings") as mock_settings:
        mock_settings.LLM_PROVIDER = "groq"
        mock_settings.GROQ_API_KEY = "groq-key-123"
        mock_settings.GROQ_MODEL_NAME = "llama-3.3-70b-versatile"
        gen = SuggestionGenerator()

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Groq Server Error"
        
        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await gen._call_gemini("test structured suggestion in JSON format")
            # Should fallback to mock
            assert "suggestion" in result

