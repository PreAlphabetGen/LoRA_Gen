import time
import logging
from typing import Dict, Tuple, Any
import anthropic
from .base import BaseProvider, SchemaError

logger = logging.getLogger(__name__)

class AnthropicProvider(BaseProvider):
    """Anthropic Claude AI provider implementation."""
    
    def __init__(self, api_key: str, model: str = "claude-3-sonnet-20240229", base_url: str = None):
        super().__init__(api_key, model, base_url)
        
        # Initialize Anthropic client
        client_kwargs = {"api_key": self.api_key}
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        
        self.client = anthropic.AsyncAnthropic(**client_kwargs)
        
        # Default generation parameters
        self.temperature = 0.7
        self.max_tokens = 8192
        self.top_p = 0.8
        
        logger.info(f"Initialized AnthropicProvider with model: {self.model}")
    
    async def _generate_json_impl(self, role: str, prompt_bundle: Dict[str, Any]) -> Tuple[Dict, int, int, int]:
        """
        Generate JSON response using Anthropic Claude.
        
        Args:
            role: The role for this request
            prompt_bundle: Dictionary containing role-specific prompts
            
        Returns:
            Tuple of (response_dict, latency_ms, input_tokens, output_tokens)
        """
        start_time = time.time()
        
        try:
            # Extract the prompt for this role
            if role not in prompt_bundle:
                raise ValueError(f"No prompt found for role: {role}")
            
            prompt_data = prompt_bundle[role]
            prompt_text = prompt_data.get("prompt", "")
            
            if not prompt_text:
                raise ValueError(f"Empty prompt for role: {role}")
            
            # Add JSON instruction
            messages = [{
                "role": "user",
                "content": f"{prompt_text}\n\nPlease respond with valid JSON only."
            }]
            
            # Make the API call
            response = await self.client.messages.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                top_p=self.top_p
            )
            
            # Calculate latency
            latency = int((time.time() - start_time) * 1000)
            
            # Extract response text
            if not response.content or len(response.content) == 0:
                raise SchemaError("Empty response from Anthropic")
            
            response_text = response.content[0].text
            if not response_text:
                raise SchemaError("Empty text content from Anthropic")
            
            # Parse JSON
            result = self._parse_json_response(response_text)
            
            # Extract token usage
            tokens_in = 0
            tokens_out = 0
            if hasattr(response, 'usage') and response.usage:
                tokens_in = getattr(response.usage, 'input_tokens', 0)
                tokens_out = getattr(response.usage, 'output_tokens', 0)
            
            logger.debug(f"Anthropic response: {len(response_text)} chars, "
                        f"{tokens_in} input tokens, {tokens_out} output tokens, "
                        f"{latency}ms latency")
            
            return result, latency, tokens_in, tokens_out
            
        except anthropic.APIError as e:
            latency = int((time.time() - start_time) * 1000)
            logger.error(f"Anthropic API error after {latency}ms: {e}")
            
            # Convert specific errors to SchemaError
            if "invalid" in str(e).lower() and "json" in str(e).lower():
                raise SchemaError(f"Anthropic returned invalid JSON: {e}")
            
            raise
        except Exception as e:
            latency = int((time.time() - start_time) * 1000)
            logger.error(f"Anthropic error after {latency}ms: {e}")
            raise
    
    def update_config(self, temperature: float = None, top_p: float = None, 
                     max_tokens: int = None) -> None:
        """Update generation configuration."""
        if temperature is not None:
            self.temperature = temperature
        if top_p is not None:
            self.top_p = top_p
        if max_tokens is not None:
            self.max_tokens = max_tokens
        
        logger.info(f"Updated Anthropic config: temp={self.temperature}, "
                   f"top_p={self.top_p}, max_tokens={self.max_tokens}")