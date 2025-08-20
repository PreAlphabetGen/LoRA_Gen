from typing import Dict
import yaml
import os
import time
import asyncio # Use asyncio for non-blocking operations
from collections import deque
from providers.base import BaseProvider
from providers.gemini import GeminiProvider
from providers.anthropic import AnthropicProvider
from providers.openai import OpenAIProvider
from providers.deepseek import DeepSeekProvider
from providers.grok import GrokProvider
from utils.app_context import app_context

class Router:
    """
    A class to route requests to the correct provider based on the role.
    Implements circuit breaking, rate limiting, and async concurrency control.
    """
    def __init__(self, config_path='config.yaml'):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.provider_classes = {
            "gemini": GeminiProvider,
            "anthropic": AnthropicProvider,
            "openai": OpenAIProvider,
            "deepseek": DeepSeekProvider,
            "grok": GrokProvider,
        }

        self.provider_instances: Dict[str, BaseProvider] = {}
        for provider_name, provider_class in self.provider_classes.items():
            model_name = self.config['providers'][provider_name]['model']
            api_key_env_var = f"{provider_name.upper()}_API_KEY"
            api_key = os.getenv(api_key_env_var)

            if not api_key:
                print(f"WARNING: API key for {provider_name} ({api_key_env_var}) not set. This provider will not be available.")
                continue
            
            base_url = self.config['providers'][provider_name].get('base_url') # Get base_url from config
            self.provider_instances[provider_name] = provider_class(api_key=api_key, model=model_name, base_url=base_url)
        
        self.role_to_provider = {
            role: self.config['roles'][role]['provider']
            for role in self.config['roles']
        }

        # Circuit Breaker state
        self.provider_status = {}
        self.circuit_breaker_threshold = self.config['runtime'].get('circuit_breaker_threshold', 3)
        self.circuit_breaker_reset_time = self.config['runtime'].get('circuit_breaker_reset_time_s', 300)
        self.retry_after_until = {provider_name: 0.0 for provider_name in self.provider_instances.keys()}

        # Rate Limiting state
        self.request_timestamps = {provider_name: deque() for provider_name in self.provider_instances.keys()}

        # Async Concurrency control
        self.max_concurrency_per_provider = self.config['runtime'].get('max_concurrency_per_provider', 5)
        self.provider_semaphores = {
            provider_name: asyncio.Semaphore(self.max_concurrency_per_provider)
            for provider_name in self.provider_instances.keys()
        }

    async def get_provider(self, role: str) -> BaseProvider:
        """
        Returns the provider instance for the given role,
        applying circuit breaker and rate limiting logic asynchronously.
        """
        provider_name = self.role_to_provider.get(role)
        if not provider_name:
            raise ValueError(f"Provider for role '{role}' not found in config.")
            
        provider_instance = self.provider_instances.get(provider_name)
        if not provider_instance:
            raise ValueError(f"Provider instance for '{provider_name}' not found. Check API key configuration.")
            
        if provider_name not in self.provider_status:
            self.provider_status[provider_name] = {
                'consecutive_failures': 0,
                'last_failure_time': 0.0,
                'is_circuit_open': False
            }

        # Circuit Breaker check
        status = self.provider_status[provider_name]
        if status['is_circuit_open']:
            time_since_last_failure = time.time() - status['last_failure_time']
            if time_since_last_failure < self.circuit_breaker_reset_time:
                if app_context.tui_state:
                    app_context.tui_state.update_provider_health(provider_name, "OPEN")
                raise Exception(f"Circuit for {provider_name} is open. Please wait {self.circuit_breaker_reset_time - time_since_last_failure:.2f} seconds.")
            else:
                status['is_circuit_open'] = False
                status['consecutive_failures'] = 0
                print(f"Circuit for {provider_name} is now half-open.")
                if app_context.tui_state:
                    app_context.tui_state.update_provider_health(provider_name, "HALF-OPEN")

        # Rate Limiting
        rpm = self.config['providers'][provider_name].get('rpm')
        if rpm:
            interval = 60.0 / rpm
            timestamps = self.request_timestamps[provider_name]
            
            while timestamps and timestamps[0] < time.time() - 60:
                timestamps.popleft()
            
            if len(timestamps) >= rpm:
                time_to_wait = timestamps[0] + interval - time.time()
                if time_to_wait > 0:
                    print(f"Rate limit hit for {provider_name}. Waiting for {time_to_wait:.2f} seconds.")
                    await asyncio.sleep(time_to_wait)
            
            timestamps.append(time.time())

        # Respect Retry-After header
        if time.time() < self.retry_after_until[provider_name]:
            sleep_time = self.retry_after_until[provider_name] - time.time()
            print(f"Provider {provider_name} is paused due to Retry-After. Waiting for {sleep_time:.2f} seconds.")
            if app_context.tui_state:
                app_context.tui_state.update_provider_health(provider_name, "PAUSED")
            await asyncio.sleep(sleep_time)

        # Acquire concurrency semaphore asynchronously
        await self.provider_semaphores[provider_name].acquire()

        return provider_instance

    def record_success(self, provider_name: str):
        if provider_name in self.provider_status:
            self.provider_status[provider_name]['consecutive_failures'] = 0
            self.provider_status[provider_name]['is_circuit_open'] = False
            print(f"Provider {provider_name} recorded success. Circuit reset.")
            if app_context.tui_state:
                app_context.tui_state.update_provider_health(provider_name, "OK")

    def record_completion(self, provider_name: str):
        self.provider_semaphores[provider_name].release()

    def record_failure(self, provider_name: str):
        if provider_name not in self.provider_status:
            self.provider_status[provider_name] = {
                'consecutive_failures': 0,
                'last_failure_time': 0.0,
                'is_circuit_open': False
            }
        
        status = self.provider_status[provider_name]
        status['consecutive_failures'] += 1
        status['last_failure_time'] = time.time()
        
        if status['consecutive_failures'] >= self.circuit_breaker_threshold:
            status['is_circuit_open'] = True
            print(f"Circuit for {provider_name} is now OPEN due to {status['consecutive_failures']} consecutive failures.")
            if app_context.tui_state:
                app_context.tui_state.update_provider_health(provider_name, "OPEN")

    def record_429_failure(self, provider_name: str, retry_after: int = 0):
        self.record_failure(provider_name)
        if retry_after > 0:
            self.retry_after_until[provider_name] = time.time() + retry_after
            print(f"Provider {provider_name} received 429. Pausing for {retry_after} seconds.")
            if app_context.tui_state:
                app_context.tui_state.update_provider_health(provider_name, "PAUSED")
        else:
            self.retry_after_until[provider_name] = time.time() + self.config['runtime'].get('backoff_base_s', 2) * 2
            print(f"Provider {provider_name} received 429 with no Retry-After. Pausing for {self.retry_after_until[provider_name] - time.time():.2f} seconds.")
            if app_context.tui_state:
                app_context.tui_state.update_provider_health(provider_name, "PAUSED")
