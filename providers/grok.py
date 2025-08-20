import os
from xai_sdk import AsyncClient
from xai_sdk.chat import user, system
from typing import Dict, Type, Tuple
from .base import BaseProvider, SchemaError
import json
from qc.schemas import QuestionerOutput, WriterOutput, CriticOutput, RedTeamOutput
from pydantic import BaseModel
import asyncio
import time
import instructor # Added
import logging # Added

class GrokProvider(BaseProvider):
    """
    Concrete implementation of the Grok provider.
    """
    def __init__(self, api_key: str, model: str, base_url: str = None):
        super().__init__(api_key, model, base_url)
        # Modified: Initialize client using instructor
        self.client = instructor.from_provider(f"xai/{self.model}", client=AsyncClient(api_key=self.api_key)) 
        # The model parameter in instructor.from_provider is for the default model, 
        # but we pass it in the create call.

    async def _generate_json_impl(self, role: str, prompt_bundle: Dict) -> Tuple[Dict, int, int, int]:
        """
        Generates a JSON response from the Grok API asynchronously.
        """
        prompt = prompt_bundle.get(role, {}).get("prompt", "")
        if not prompt:
            raise ValueError(f"Prompt for role '{role}' not found in prompt_bundle.")

        schema_map: Dict[str, Type[BaseModel]] = {
            "questioner": QuestionerOutput,
            "writer": WriterOutput,
            "critic": CriticOutput,
            "redteam": RedTeamOutput,
        }

        output_schema = schema_map.get(role)
        if not output_schema:
            raise ValueError(f"No Pydantic schema defined for role '{role}'.")

        start_time = time.time()
        try:
            # Log the request
            logging.info(f"Grok Request - Role: {role}, Prompt: {prompt}")

            response = await self.client.chat.completions.create(
                model=self.model,
                response_model=output_schema, # Pass the Pydantic schema here
                messages=[
                    system("You are a helpful assistant designed to output JSON."),
                    user(prompt)
                ]
            )
            end_time = time.time()
            latency_ms = int((end_time - start_time) * 1000)

            generated_json = response.model_dump()

            # Grok SDK might not expose token usage directly in response. For now, use placeholders.
            # This would need to be updated if xai_sdk provides this info.
            tokens_in = 0 # Placeholder
            tokens_out = 0 # Placeholder

            # Log the response
            logging.info(f"Grok Response - Role: {role}, Generated JSON: {generated_json}")

            return generated_json, latency_ms, tokens_in, tokens_out
        except Exception as e:
            logging.error(f"Error generating JSON from Grok: {e}") # Log the error
            raise SchemaError(f"Error generating JSON from Grok: {e}")
