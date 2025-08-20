import os
import google.generativeai as genai
from typing import Dict, Type, Tuple
from .base import BaseProvider, SchemaError
import json
from qc.schemas import QuestionerOutput, WriterOutput, CriticOutput, RedTeamOutput
from pydantic import BaseModel
import asyncio
import time
import logging # Added

class GeminiProvider(BaseProvider):
    """
    Concrete implementation of the Gemini provider.
    """
    def __init__(self, api_key: str, model: str, base_url: str = None):
        super().__init__(api_key, model, base_url)
        genai.configure(api_key=self.api_key)
        self.model_client = genai.GenerativeModel(self.model)

    async def _generate_json_impl(self, role: str, prompt_bundle: Dict) -> Tuple[Dict, int, int, int]:
        """
        Generates a JSON response from the Gemini API asynchronously.
        """
        prompt = prompt_bundle.get(role, {}).get("prompt", "")
        if not prompt:
            raise ValueError(f"Prompt for role '{role}' not found in prompt_bundle.")

        schema_map: Dict[str, Type[BaseModel]] = {
            "questioner": QuestionerOutput,
            "writer": WriterOutput,
            "critic": CriticOutput,
            "rewriter": WriterOutput, # Rewriter uses WriterOutput schema
            "redteam": RedTeamOutput,
        }

        output_schema = schema_map.get(role)
        if not output_schema:
            raise ValueError(f"No Pydantic schema defined for role '{role}'.")

        start_time = time.time()
        
        try: # Added try-except block
            # Log the request
            logging.info(f"Gemini Request - Role: {role}, Prompt: {prompt}")

            response = await self.model_client.generate_content_async(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    response_mime_type="application/json",
                    response_schema=output_schema
                )
            )
            end_time = time.time()
            latency_ms = int((end_time - start_time) * 1000)

            # Extract token counts
            tokens_in = response.usage_metadata.prompt_token_count if hasattr(response, 'usage_metadata') else 0
            tokens_out = response.usage_metadata.candidates_token_count if hasattr(response, 'usage_metadata') else 0

            generated_json = self._parse_json_response(response.text)

            # Log the response
            logging.info(f"Gemini Response - Role: {role}, Generated JSON: {generated_json}")

            return generated_json, latency_ms, tokens_in, tokens_out
        except Exception as e:
            logging.error(f"Error generating JSON from Gemini: {e}") # Log the error
            raise SchemaError(f"Error generating JSON from Gemini: {e}")