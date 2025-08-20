import time
import logging
from typing import Dict, Tuple, Any
import google.generativeai as genai
from .base import BaseProvider, SchemaError

logger = logging.getLogger(__name__)

class GeminiProvider(BaseProvider):
    """Google Gemini AI provider implementation."""
    
    def __init__(self, api_key: str, model: str = "gemini-1.5-pro", base_url: str = None):
        super().__init__(api_key, model, base_url)
        
        # Configure Gemini
        genai.configure(api_key=self.api_key)
        
        # Initialize the model
        self.client = genai.GenerativeModel(
            model_name=self.model,
            generation_config={
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 40,
                "max_output_tokens": 8192,
                "response_mime_type": "application/json",
            }
        )
        
        logger.info(f"Initialized GeminiProvider with model: {self.model}")
    
    async def _generate_json_impl(self, role: str, prompt_bundle: Dict[str, Any]) -> Tuple[Dict, int, int, int]:
        """
        Generate JSON response using Gemini.
        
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
            
            # Add JSON instruction to ensure proper formatting
            full_prompt = f"{prompt_text}\n\nPlease respond with valid JSON only."
            
            # Make the API call
            response = await self.client.generate_content_async(full_prompt)
            
            # Calculate latency
            latency = int((time.time() - start_time) * 1000)
            
            # Extract response text
            if not response.text:
                raise SchemaError("Empty response from Gemini")
            
            # Parse JSON
            result = self._parse_json_response(response.text)
            
            # Extract token usage
            tokens_in = 0
            tokens_out = 0
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                tokens_in = getattr(response.usage_metadata, 'prompt_token_count', 0)
                tokens_out = getattr(response.usage_metadata, 'candidates_token_count', 0)
            
            logger.debug(f"Gemini response: {len(response.text)} chars, "
                        f"{tokens_in} input tokens, {tokens_out} output tokens, "
                        f"{latency}ms latency")
            
            return result, latency, tokens_in, tokens_out
            
        except Exception as e:
            latency = int((time.time() - start_time) * 1000)
            logger.error(f"Gemini API error after {latency}ms: {e}")
            
            # Convert specific errors to SchemaError
            if "invalid" in str(e).lower() and "json" in str(e).lower():
                raise SchemaError(f"Gemini returned invalid JSON: {e}")
            
            raise
    
    def update_config(self, temperature: float = None, top_p: float = None, 
                     max_tokens: int = None) -> None:
        """Update generation configuration."""
        config = {}
        if temperature is not None:
            config["temperature"] = temperature
        if top_p is not None:
            config["top_p"] = top_p
        if max_tokens is not None:
            config["max_output_tokens"] = max_tokens
        
        if config:
            # Recreate client with new config
            generation_config = {
                "temperature": config.get("temperature", 0.7),
                "top_p": config.get("top_p", 0.8),
                "top_k": 40,
                "max_output_tokens": config.get("max_output_tokens", 8192),
                "response_mime_type": "application/json",
            }
            
            self.client = genai.GenerativeModel(
                model_name=self.model,
                generation_config=generation_config
            )
            
            logger.info(f"Updated Gemini config: {config}")