import os
from anthropic import AsyncAnthropic
from typing import Dict, Tuple
from .base import BaseProvider, SchemaError
import json
import asyncio
import time
import logging # Added

class AnthropicProvider(BaseProvider):
    """
    Concrete implementation of the Anthropic provider.
    """
    def __init__(self, api_key: str, model: str, base_url: str = None):
        super().__init__(api_key, model, base_url)
        client_kwargs = {"api_key": self.api_key}
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        self.client = AsyncAnthropic(**client_kwargs)

    async def _generate_json_impl(self, role: str, prompt_bundle: Dict) -> Tuple[Dict, int, int, int]:
        """
        Generates a JSON response from the Anthropic API asynchronously.
        """
        prompt = prompt_bundle.get(role, {}).get("prompt", "")
        if not prompt:
            raise ValueError(f"Prompt for role '{role}' not found in prompt_bundle.")

        start_time = time.time()
        
        try: # Added try-except block
            # Log the request
            logging.info(f"Anthropic Request - Role: {role}, Prompt: {prompt}")

            response = await self.client.messages.create(
                model=self.model,
                max_tokens=4096, # Increased max_tokens for potentially larger JSON outputs
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            end_time = time.time()
            latency_ms = int((end_time - start_time) * 1000)

            json_text = response.content[0].text
            tokens_in = response.usage.input_tokens if hasattr(response, 'usage') else 0
            tokens_out = response.usage.output_tokens if hasattr(response, 'usage') else 0

            generated_json = self._parse_json_response(json_text)

            # Log the response
            logging.info(f"Anthropic Response - Role: {role}, Generated JSON: {generated_json}")

            return generated_json, latency_ms, tokens_in, tokens_out
        except Exception as e:
            logging.error(f"Error generating JSON from Anthropic: {e}") # Log the error
            raise SchemaError(f"Error generating JSON from Anthropic: {e}")