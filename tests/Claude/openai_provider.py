import time
import logging
from typing import Dict, Tuple, Any
import openai
from .base import BaseProvider, SchemaError

logger = logging.getLogger(__name__)

class OpenAIProvider(BaseProvider):
    """OpenAI GPT provider implementation."""
    
    def __init__(self, api_key: str, model: str = "gpt-4", base_url: str = None):
        super().__init__(api_key, model, base_url)
        
        # Initialize OpenAI client
        client_kwargs = {"api_key": self.api_key}
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        
        self.client = openai.AsyncOpenAI(**client_kwargs)
        
        # Default generation parameters
        self.temperature = 0.7
        self.max_tokens = 8192
        self.top_p = 0.8
        
        logger.info(f"Initialized OpenAIProvider with model: {self.model}")
    
    async def _generate_json_impl(self, role: str, prompt_bundle: Dict[str, Any]) -> Tuple[Dict, int, int, int]:
        """
        Generate JSON response using OpenAI GPT.
        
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
            
            # Prepare messages
            messages = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant that responds only in valid JSON format."
                },
                {
                    "role": "user",
                    "content": f"{prompt_text}\n\nPlease respond with valid JSON only."
                }
            ]
            
            # Make the API call
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                top_p=self.top_p,
                response_format={"type": "json_object"}
            )
            
            # Calculate latency
            latency = int((time.time() - start_time) * 1000)
            
            # Extract response text
            if not response.choices or len(response.choices) == 0:
                raise SchemaError("No choices in OpenAI response")
            
            choice = response.choices[0]
            if not choice.message or not choice.message.content:
                raise SchemaError("Empty message content from OpenAI")
            
            response_text = choice.message.content
            
            # Parse JSON
            result = self._parse_json_response(response_text)
            
            # Extract token usage
            tokens_in = 0
            tokens_out = 0
            if hasattr(response, 'usage') and response.usage:
                tokens_in = getattr(response.usage, 'prompt_tokens', 0)
                tokens_out = getattr(response.usage, 'completion_tokens', 0)
            
            logger.debug(f"OpenAI response: {len(response_text)} chars, "
                        f"{tokens_in} input tokens, {tokens_out} output tokens, "
                        f"{latency}ms latency")
            
            return result, latency, tokens_in, tokens_out
            
        except openai.APIError as e:
            latency = int((time.time() - start_time) * 1000)
            logger.error(f"OpenAI API error after {latency}ms: {e}")
            
            # Convert specific errors to SchemaError
            if "invalid" in str(e).lower() and "json" in str(e).lower():
                raise SchemaError(f"OpenAI returned invalid JSON: {e}")
            
            raise
        except Exception as e:
            latency = int((time.time() - start_time) * 1000)
            logger.error(f"OpenAI error after {latency}ms: {e}")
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
        
        logger.info(f"Updated OpenAI config: temp={self.temperature}, "
                   f"top_p={self.top_p}, max_tokens={self.max_tokens}")