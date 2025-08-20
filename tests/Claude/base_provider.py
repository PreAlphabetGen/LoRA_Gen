import json
import time
import logging
from abc import ABC, abstractmethod
from typing import Dict, Tuple, Any
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_not_exception_type

logger = logging.getLogger(__name__)

class SchemaError(Exception):
    """Raised when the response doesn't match the expected schema or is invalid JSON."""
    pass

def _retry_if_not_schema_error(exception):
    """Don't retry on SchemaError - these are likely permanent failures."""
    return not isinstance(exception, SchemaError)

class BaseProvider(ABC):
    """Abstract base class for all AI providers."""
    
    def __init__(self, api_key: str, model: str, base_url: str = None):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @retry(
        retry=retry_if_not_exception_type(SchemaError),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        stop=stop_after_attempt(5),
        reraise=True
    )
    async def generate_json(self, role: str, prompt_bundle: Dict[str, Any]) -> Tuple[Dict, int, int, int]:
        """
        Generate JSON response using the provider.
        
        Args:
            role: The role/purpose for the request
            prompt_bundle: Dictionary containing prompts for the role
            
        Returns:
            Tuple of (response_dict, latency_ms, tokens_in, tokens_out)
            
        Raises:
            SchemaError: When response is invalid JSON or doesn't match schema
        """
        start_time = time.time()
        
        try:
            result, latency, tokens_in, tokens_out = await self._generate_json_impl(role, prompt_bundle)
            
            # Validate that result is a dictionary
            if not isinstance(result, dict):
                raise SchemaError(f"Response is not a valid JSON object: {type(result)}")
                
            return result, latency, tokens_in, tokens_out
            
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}")
            raise SchemaError(f"Invalid JSON response: {e}")
        except Exception as e:
            # Calculate elapsed time for logging
            elapsed = int((time.time() - start_time) * 1000)
            self.logger.error(f"Error in {self.__class__.__name__}.generate_json after {elapsed}ms: {e}")
            raise
    
    @abstractmethod
    async def _generate_json_impl(self, role: str, prompt_bundle: Dict[str, Any]) -> Tuple[Dict, int, int, int]:
        """
        Implementation-specific method for generating JSON.
        
        Returns:
            Tuple of (response_dict, latency_ms, tokens_in, tokens_out)
        """
        pass
    
    def _parse_json_response(self, text: str) -> Dict:
        """
        Parse JSON response text, handling common formatting issues.
        
        Args:
            text: Raw response text
            
        Returns:
            Parsed JSON dictionary
            
        Raises:
            SchemaError: If JSON is invalid
        """
        try:
            # Strip whitespace and common markdown formatting
            clean_text = text.strip()
            if clean_text.startswith("```json"):
                clean_text = clean_text[7:]
            if clean_text.endswith("```"):
                clean_text = clean_text[:-3]
            clean_text = clean_text.strip()
            
            return json.loads(clean_text)
        except json.JSONDecodeError as e:
            raise SchemaError(f"Failed to parse JSON: {e}. Raw text: {text[:200]}...")
    
    async def test_connection(self) -> bool:
        """
        Test if the provider connection is working.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            test_prompt = {"test": {"prompt": "Say 'hello' in JSON format with a 'message' field."}}
            result, _, _, _ = await self.generate_json("test", test_prompt)
            return isinstance(result, dict) and len(result) > 0
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False