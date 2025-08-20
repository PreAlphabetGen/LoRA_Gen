import os
import unittest
from unittest.mock import patch, MagicMock, AsyncMock
from providers.gemini import GeminiProvider
from providers.anthropic import AnthropicProvider
from providers.openai import OpenAIProvider
from providers.deepseek import DeepSeekProvider
from providers.grok import GrokProvider
from providers.base import BaseProvider, SchemaError
import asyncio
from tenacity import retry, wait_exponential, stop_after_attempt, before_sleep_log
import logging
import json

logger = logging.getLogger(__name__)

class MockProvider(BaseProvider):
    def __init__(self, api_key: str, model: str, behavior: str = "success"):
        super().__init__(api_key, model)
        self.behavior = behavior
        self.call_count = 0
        logger.debug(f"MockProvider initialized with behavior: {self.behavior}")

    async def _generate_json_impl(self, role: str, prompt_bundle: dict) -> tuple[dict, int, int, int]:
        self.call_count += 1
        logger.debug(f"MockProvider._generate_json_impl called. Call count: {self.call_count}, Behavior: {self.behavior}")
        if self.behavior == "schema_error":
            logger.debug("MockProvider._generate_json_impl: Raising SchemaError")
            raise SchemaError("Invalid JSON")
        elif self.behavior == "retry_then_success":
            if self.call_count < 3:
                logger.debug(f"MockProvider._generate_json_impl: Raising ValueError (Transient error) for call {self.call_count}")
                raise ValueError("Transient error")
            logger.debug("MockProvider._generate_json_impl: Returning success")
            return {"status": "success"}, 100, 10, 5
        elif self.behavior == "always_fail":
            logger.debug("MockProvider._generate_json_impl: Raising ValueError (Persistent error)")
            raise ValueError("Persistent error")
        elif self.behavior == "json_decode_error":
            logger.debug("MockProvider._generate_json_impl: Raising json.JSONDecodeError")
            raise json.JSONDecodeError("Invalid JSON", "", 0)
        logger.debug("MockProvider._generate_json_impl: Returning success (default behavior)")
        return {"status": "success"}, 100, 10, 5

class TestProviders(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        """Set up test environment"""
        # Clear any existing environment variables that might interfere
        self.original_env = {}
        for key in ['GEMINI_API_KEY', 'ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'GROK_API_KEY']:
            if key in os.environ:
                self.original_env[key] = os.environ[key]
                del os.environ[key]

    def tearDown(self):
        """Clean up test environment"""
        # Restore original environment variables
        for key, value in self.original_env.items():
            os.environ[key] = value

    @patch('google.generativeai.GenerativeModel')
    @patch('google.generativeai.configure')
    async def test_gemini_provider_success(self, mock_configure, MockGenerativeModel):
        logger.debug("Running test_gemini_provider_success")
        mock_instance = MockGenerativeModel.return_value
        mock_response = MagicMock()
        mock_response.text = '{"key": "value"}'
        mock_response.usage_metadata = MagicMock(prompt_token_count=10, candidates_token_count=5, total_token_count=15)
        mock_instance.generate_content_async = AsyncMock(return_value=mock_response)

        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test_key'}):
            provider = GeminiProvider("test_api_key", "test_model")
            logger.debug("GeminiProvider initialized in test.")
            result, latency, tokens_in, tokens_out = await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})
            self.assertEqual(result, {"key": "value"})
            self.assertIsInstance(latency, int)
            self.assertEqual(tokens_in, 10)
            self.assertEqual(tokens_out, 5)

    @patch('google.generativeai.GenerativeModel')
    @patch('google.generativeai.configure')
    async def test_gemini_provider_schema_error(self, mock_configure, MockGenerativeModel):
        logger.debug("Running test_gemini_provider_schema_error")
        mock_instance = MockGenerativeModel.return_value
        mock_response = MagicMock()
        mock_response.text = '{"key": "value"'  # Malformed JSON
        mock_response.usage_metadata = MagicMock(prompt_token_count=10, candidates_token_count=5, total_token_count=15)
        mock_instance.generate_content_async = AsyncMock(return_value=mock_response)

        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test_key'}):
            provider = GeminiProvider("test_api_key", "test_model")
            logger.debug("GeminiProvider initialized in test.")
            with self.assertRaises(SchemaError):
                await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})

    async def test_anthropic_provider_success(self):
        logger.debug("Running test_anthropic_provider_success")
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            provider = AnthropicProvider("test_api_key", "test_model")

            with patch.object(provider, 'client', new_callable=AsyncMock) as mock_client:
                mock_response = MagicMock()
                mock_response.content = [MagicMock(text='{"key": "value"}')]
                mock_response.usage = MagicMock(input_tokens=10, output_tokens=5)
                mock_client.messages = MagicMock()
                mock_client.messages.create = AsyncMock(return_value=mock_response)

                logger.debug("AnthropicProvider initialized in test.")
                result, latency, tokens_in, tokens_out = await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})
                self.assertEqual(result, {"key": "value"})
                self.assertIsInstance(latency, int)
                self.assertEqual(tokens_in, 10)
                self.assertEqual(tokens_out, 5)

    async def test_anthropic_provider_schema_error(self):
        logger.debug("Running test_anthropic_provider_schema_error")
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            provider = AnthropicProvider("test_api_key", "test_model")

            with patch.object(provider, 'client', new_callable=AsyncMock) as mock_client:
                mock_response = MagicMock()
                mock_response.content = [MagicMock(text='{"key": "value"')]  # Malformed JSON
                mock_response.usage = MagicMock(input_tokens=10, output_tokens=5)
                mock_client.messages = MagicMock()
                mock_client.messages.create = AsyncMock(return_value=mock_response)

                logger.debug("AnthropicProvider initialized in test.")
                with self.assertRaises(SchemaError):
                    await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})

    async def test_openai_provider_success(self):
        logger.debug("Running test_openai_provider_success")
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test_key'}):
            provider = OpenAIProvider("test_api_key", "test_model")

            with patch.object(provider, 'client', new_callable=AsyncMock) as mock_client:
                mock_response = MagicMock()
                mock_response.choices = [MagicMock(message=MagicMock(content='{"key": "value"}'))]
                mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5, total_tokens=15)
                mock_client.chat = MagicMock()
                mock_client.chat.completions = MagicMock()
                mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

                logger.debug("OpenAIProvider initialized in test.")
                result, latency, tokens_in, tokens_out = await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})
                self.assertEqual(result, {"key": "value"})
                self.assertIsInstance(latency, int)
                self.assertEqual(tokens_in, 10)
                self.assertEqual(tokens_out, 5)

    async def test_openai_provider_schema_error(self):
        logger.debug("Running test_openai_provider_schema_error")
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test_key'}):
            provider = OpenAIProvider("test_api_key", "test_model")

            with patch.object(provider, 'client', new_callable=AsyncMock) as mock_client:
                mock_response = MagicMock()
                mock_response.choices = [MagicMock(message=MagicMock(content='invalid json'))]
                mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5, total_tokens=15)
                mock_client.chat = MagicMock()
                mock_client.chat.completions = MagicMock()
                mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

                logger.debug("OpenAIProvider initialized in test.")
                with self.assertRaises(SchemaError):
                    await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})

    async def test_deepseek_provider_success(self):
        logger.debug("Running test_deepseek_provider_success")
        with patch.dict('os.environ', {'DEEPSEEK_API_KEY': 'test_key'}):
            provider = DeepSeekProvider("test_api_key", "test_model")

            with patch.object(provider, 'client', new_callable=AsyncMock) as mock_client:
                mock_response = MagicMock()
                mock_response.choices = [MagicMock(message=MagicMock(content='{"key": "value"}'))]
                mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5, total_tokens=15)
                mock_client.chat = MagicMock()
                mock_client.chat.completions = MagicMock()
                mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

                logger.debug("DeepSeekProvider initialized in test.")
                result, latency, tokens_in, tokens_out = await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})
                self.assertEqual(result, {"key": "value"})
                self.assertIsInstance(latency, int)
                self.assertEqual(tokens_in, 10)
                self.assertEqual(tokens_out, 5)

    async def test_deepseek_provider_schema_error(self):
        logger.debug("Running test_deepseek_provider_schema_error")
        with patch.dict('os.environ', {'DEEPSEEK_API_KEY': 'test_key'}):
            provider = DeepSeekProvider("test_api_key", "test_model")

            with patch.object(provider, 'client', new_callable=AsyncMock) as mock_client:
                mock_response = MagicMock()
                mock_response.choices = [MagicMock(message=MagicMock(content='not valid json'))]
                mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5, total_tokens=15)
                mock_client.chat = MagicMock()
                mock_client.chat.completions = MagicMock()
                mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

                logger.debug("DeepSeekProvider initialized in test.")
                with self.assertRaises(SchemaError):
                    await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})

    async def test_grok_provider_success(self):
        logger.debug("Running test_grok_provider_success")
        
        class MockGrokContent:
            def model_dump(self): # Changed to model_dump
                return {'key': 'value'} # Returns a dictionary

        class MockGrokStructuredSampleResponse:
            def __init__(self):
                self.content = MockGrokContent()
                self.usage = MagicMock(prompt_tokens=10, completion_tokens=5) # For token calculation

        with patch('xai_sdk.Client') as MockGrokClient:
            mock_client = MockGrokClient.return_value
            mock_client.chat = MagicMock()
            mock_client.chat.structured_sample = AsyncMock(return_value=MockGrokStructuredSampleResponse())

            with patch.dict('os.environ', {'GROK_API_KEY': 'test_key'}):
                provider = GrokProvider("test_api_key", "test_model")
                provider.client = mock_client
                
                logger.debug("GrokProvider initialized in test.")
                result, latency, tokens_in, tokens_out = await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})
                self.assertEqual(result, {"key": "value"})
                self.assertIsInstance(latency, int)
                self.assertEqual(tokens_in, 0) # Grok returns 0 for now
                self.assertEqual(tokens_out, 0) # Grok returns 0 for now

    async def test_grok_provider_schema_error(self):
        logger.debug("Running test_grok_provider_schema_error")
        
        # Mock structured_sample to raise an error that GrokProvider will catch and re-raise as SchemaError
        with patch('xai_sdk.Client') as MockGrokClient:
            mock_client = MockGrokClient.return_value
            mock_client.chat = MagicMock()
            # Simulate a validation error from xai_sdk.Client.chat.structured_sample
            mock_client.chat.structured_sample = AsyncMock(side_effect=ValueError("Schema validation failed"))

            with patch.dict('os.environ', {'GROK_API_KEY': 'test_key'}):
                provider = GrokProvider("test_api_key", "test_model")
                provider.client = mock_client
                
                logger.debug("GrokProvider initialized in test.")
                with self.assertRaises(SchemaError):
                    await provider.generate_json("writer", {"writer": {"prompt": "test prompt"}})

class TestBaseProvider(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        """Set up logging for base provider tests"""
        logging.basicConfig(level=logging.DEBUG)

    async def test_schema_error_no_retry(self):
        logger.debug("Running test_schema_error_no_retry")
        provider = MockProvider("test_key", "test_model", behavior="schema_error")
        with self.assertRaises(SchemaError):
            await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(provider.call_count, 1)  # Should not retry on SchemaError

    async def test_retry_then_success(self):
        logger.debug("Running test_retry_then_success")
        provider = MockProvider("test_key", "test_model", behavior="retry_then_success")
        result, latency, tokens_in, tokens_out = await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(result, {"status": "success"})
        self.assertEqual(provider.call_count, 3)  # Should retry twice then succeed
        self.assertIsInstance(latency, int)
        self.assertEqual(tokens_in, 10)
        self.assertEqual(tokens_out, 5)

    async def test_always_fail_max_attempts(self):
        logger.debug("Running test_always_fail_max_attempts")
        provider = MockProvider("test_key", "test_model", behavior="always_fail")
        with self.assertRaises(ValueError):
            await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(provider.call_count, 5)  # Should retry 5 times and then fail

    async def test_json_decode_error_converts_to_schema_error(self):
        logger.debug("Running test_json_decode_error_converts_to_schema_error")
        provider = MockProvider("test_key", "test_model", behavior="json_decode_error")
        with self.assertRaises(SchemaError):
            await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(provider.call_count, 1)  # Should not retry on JSONDecodeError -> SchemaError

    async def test_provider_handles_empty_response(self):
        logger.debug("Running test_provider_handles_empty_response")
        provider = MockProvider("test_key", "test_model", behavior="success")
        
        # Test that the provider can handle various edge cases
        result, latency, tokens_in, tokens_out = await provider.generate_json("role", {"prompt": ""})
        self.assertEqual(result, {"status": "success"})
        self.assertGreaterEqual(latency, 0)
        self.assertGreaterEqual(tokens_in, 0)
        self.assertGreaterEqual(tokens_out, 0)

if __name__ == '__main__':
    # Set up logging for test execution
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Run the tests
    unittest.main(verbosity=2)