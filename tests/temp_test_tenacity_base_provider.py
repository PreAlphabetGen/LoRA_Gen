import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
from tenacity import retry, wait_exponential, stop_after_attempt, before_sleep_log, RetryCallState, retry_if_exception
import logging

# Assume these are defined in providers/base.py
class SchemaError(Exception):
    pass

def _retry_if_not_schema_error(exception: Exception) -> bool:
    if isinstance(exception, RetryCallState):
        original_exception = exception.outcome.exception()
        print(f"Checking original exception for retry: {type(original_exception).__name__}")
        return not isinstance(original_exception, SchemaError)
    print(f"Checking exception for retry: {type(exception).__name__}")
    return not isinstance(exception, SchemaError)

logger = logging.getLogger(__name__)

class MockBaseProvider: # Not inheriting from ABC, just mimicking the structure
    def __init__(self):
        self.call_count = 0
        self._generate_json_impl_mock = AsyncMock()

    async def _generate_json_impl(self, role: str, prompt_bundle: dict) -> tuple[dict, int, int, int]:
        self.call_count += 1
        return await self._generate_json_impl_mock(role, prompt_bundle)

    @retry(
        wait=wait_exponential(multiplier=1, min=4, max=10),
        stop=stop_after_attempt(5),
        reraise=True,
        retry=retry_if_exception(_retry_if_not_schema_error),
        before_sleep=before_sleep_log(logger, logging.INFO, exc_info=True),
    )
    async def generate_json(self, role: str, prompt_bundle: dict) -> tuple[dict, int, int, int]:
        return await self._generate_json_impl(role, prompt_bundle)

class TestBaseProviderRetry(unittest.IsolatedAsyncioTestCase):
    async def test_schema_error_no_retry(self):
        provider = MockBaseProvider()
        provider._generate_json_impl_mock.side_effect = SchemaError("Test SchemaError")

        with self.assertRaises(SchemaError):
            await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(provider.call_count, 1)

    async def test_retry_then_success(self):
        provider = MockBaseProvider()
        provider._generate_json_impl_mock.side_effect = [
            ValueError("Transient error"),
            ValueError("Transient error"),
            ({"status": "success"}, 100, 10, 5)
        ]

        result, _, _, _ = await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(result, {"status": "success"})
        self.assertEqual(provider.call_count, 3)

    async def test_always_fail_max_attempts(self):
        provider = MockBaseProvider()
        provider._generate_json_impl_mock.side_effect = ValueError("Persistent error")

        with self.assertRaises(ValueError):
            await provider.generate_json("role", {"prompt": "test"})
        self.assertEqual(provider.call_count, 5)

if __name__ == '__main__':
    unittest.main()
