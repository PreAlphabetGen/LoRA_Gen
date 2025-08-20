import os
import json
import time
import logging
import asyncio
from typing import Dict, Tuple
from .base import BaseProvider, SchemaError
from qc.schemas import QuestionerOutput
from google import genai  # google-genai SDK

class GeminiProvider(BaseProvider):
    """
    Concrete implementation of the Gemini provider using google-genai.
    Supports asynchronous invocation by wrapping the sync API.
    """
    def __init__(self, api_key: str, model: str = "gemini-pro", base_url: str = None):
        super().__init__(api_key, model, base_url)
        self.api_key = api_key
        self.model = model

    async def _generate_json_impl(self, task: str, prompt_bundle: Dict) -> Tuple[Dict, int, int, int]:
        """
        Asynchronously generates a JSON response from the Gemini API.
        """
        prompt = prompt_bundle.get("prompt", "")
        if not prompt:
            raise ValueError("Prompt not found in prompt_bundle.")

        if task not in ["generate_questions", "rewrite_questions"]:
            raise ValueError(f"No Pydantic schema defined for task '{task}'.")

        start_time = time.time()
        try:
            logging.info(f"Gemini Request - Task: {task}, Model: {self.model}")

            # Wrap synchronous call in asyncio's thread executor
            response = await asyncio.to_thread(
                genai.generate,
                prompt,
                model=self.model,
                api_key=self.api_key,
            )
            end_time = time.time()
            latency_ms = int((end_time - start_time) * 1000)

            tokens_in = getattr(response, 'prompt_token_count', 0)
            tokens_out = getattr(response, 'candidates_token_count', 0)

            text = getattr(response, 'text', None)
            if text is None and hasattr(response, 'candidates'):
                text = response.candidates[0].text

            try:
                generated_json = json.loads(text)
                validated = QuestionerOutput.parse_obj(generated_json)
            except Exception as e:
                logging.error(f"Schema validation error: {e}")
                raise SchemaError(f"Schema validation error: {e}")

            logging.info(f"Gemini Response - Task: {task}, Success")
            return validated.dict(), latency_ms, tokens_in, tokens_out

        except Exception as e:
            logging.error(f"Error generating JSON from Gemini: {e}")
            raise SchemaError(f"Error generating JSON from Gemini: {e}")