import unittest
import asyncio
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception, RetryCallState

class SchemaError(Exception):
    pass

def _retry_if_not_schema_error(exception: Exception) -> bool:
    if isinstance(exception, RetryCallState):
        original_exception = exception.outcome.exception()
        print(f"Checking original exception for retry: {type(original_exception).__name__}")
        return not isinstance(original_exception, SchemaError)
    print(f"Checking exception for retry: {type(exception).__name__}")
    return not isinstance(exception, SchemaError)

class TestTenacitySchemaError(unittest.IsolatedAsyncioTestCase):
    async def test_schema_error_no_retry_isolated(self):
        call_count = 0
        @retry(
            stop=stop_after_attempt(5),
            wait=wait_fixed(0.01),
            retry=retry_if_exception(_retry_if_not_schema_error)
        )
        async def flaky_function():
            nonlocal call_count
            call_count += 1
            raise SchemaError("Test SchemaError")

        with self.assertRaises(SchemaError):
            await flaky_function()
        self.assertEqual(call_count, 1)

if __name__ == '__main__':
    unittest.main()
