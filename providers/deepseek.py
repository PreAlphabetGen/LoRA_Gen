import os
from openai import AsyncOpenAI
from typing import Dict, Tuple
from .base import BaseProvider, SchemaError
import json
import asyncio
import time
import logging # Added

class DeepSeekProvider(BaseProvider):
    """
    Concrete implementation of the DeepSeek provider.
    """
    def __init__(self, api_key: str, model: str, base_url: str = None):
        super().__init__(api_key, model, base_url)
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url or "https://api.deepseek.com/v1"
        )

    async def _generate_json_impl(self, role: str, prompt_bundle: Dict) -> Tuple[Dict, int, int, int]:
        """
        Generates a JSON response from the DeepSeek API asynchronously.
        """
        prompt = prompt_bundle.get(role, {}).get("prompt", "")
        if not prompt:
            raise ValueError(f"Prompt for role '{role}' not found in prompt_bundle.")

        start_time = time.time()
        
        try: # Added try-except block
            # Log the request
            logging.info(f"DeepSeek Request - Role: {role}, Prompt: {prompt}")

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant designed to output JSON."},
                    {"role": "user", "content": prompt}
                ],
                response_format={ "type": "json_object" }
            )
            end_time = time.time()
            latency_ms = int((end_time - start_time) * 1000)

            tokens_in = response.usage.prompt_tokens if hasattr(response, 'usage') else 0
            tokens_out = response.usage.completion_tokens if hasattr(response, 'usage') else 0

            generated_json = self._parse_json_response(response.choices[0].message.content)

            # Log the response
            logging.info(f"DeepSeek Response - Role: {role}, Generated JSON: {generated_json}")

            return generated_json, latency_ms, tokens_in, tokens_out
        except Exception as e:
            logging.error(f"Error generating JSON from DeepSeek: {e}") # Log the error
            raise SchemaError(f"Error generating JSON from DeepSeek: {e}")