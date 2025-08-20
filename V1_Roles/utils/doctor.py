import dotenv
dotenv.load_dotenv()

import argparse
import yaml
import os

from providers.gemini import GeminiProvider
from providers.anthropic import AnthropicProvider
from providers.openai import OpenAIProvider
from providers.deepseek import DeepSeekProvider
from providers.grok import GrokProvider

def pipeline_doctor(args=None, provider_to_test: str = None, api_key_override: str = None, model_name_override: str = None, base_url_override: str = None):
    """
    Verifies providers, keys, models, and JSON schema echo.
    If provider_to_test is specified, only that provider is tested.
    Returns a dictionary of test results.
    """
    print("Running pipeline doctor...")
    results = {}
    
    config_path = 'config.yaml'
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    print(f"[pipeline_doctor] Loaded config: {config}")

    providers_map = {
        "gemini": GeminiProvider,
        "anthropic": AnthropicProvider,
        "openai": OpenAIProvider,
        "deepseek": DeepSeekProvider,
        "grok": GrokProvider,
    }

    for role, role_config in config['roles'].items():
        provider_name = role_config['provider']
        if provider_to_test and provider_name != provider_to_test:
            continue

        model_name = config['providers'][provider_name]['model']
        print(f"\n--- Checking {role} role with {provider_name} ({model_name}) ---")
        
        provider_class = providers_map.get(provider_name)
        if not provider_class:
            message = f"  Provider '{provider_name}' not found in providers map. SKIPPING."
            print(message)
            results[provider_name] = {"status": "SKIPPED", "message": message}
            continue

        # Determine API key and model name for instantiation
        api_key = api_key_override if api_key_override else os.getenv(f"{provider_name.upper()}_API_KEY")
        model_name_to_use = model_name_override if model_name_override else config['providers'][provider_name]['model']

        # Temporarily override base_url in config if provided
        original_base_url = None
        if base_url_override:
            if 'base_url' in config['providers'][provider_name]:
                original_base_url = config['providers'][provider_name]['base_url']
            config['providers'][provider_name]['base_url'] = base_url_override

        if not api_key:
            message = f"  API key for {provider_name} not provided and not set in environment variables. SKIPPING."
            print(message)
            results[provider_name] = {"status": "SKIPPED", "message": message}
            # Restore original base_url if it was overridden
            if base_url_override and original_base_url is not None:
                config['providers'][provider_name]['base_url'] = original_base_url
            continue

        try:
            # Pass rpm to provider for internal rate limiting (if any, though Router handles primary RL)
            rpm = config['providers'][provider_name].get('rpm', 60)
            provider_instance = provider_class(api_key=api_key, model=model_name_to_use, rpm=rpm)
            print(f"  {provider_name} provider initialized successfully with model '{model_name_to_use}'.")
            
            # Attempt a simple JSON echo call
            # This is a generic test, actual prompt structure might vary
            test_prompt = "Echo this JSON: {\"status\": \"ok\"}"
            test_prompt_bundle = {role: {"prompt": test_prompt}}
            
            response_json, _, _, _ = provider_instance.generate_json(role, test_prompt_bundle)
            
            if response_json.get("status") == "ok":
                message = f"  {provider_name} JSON echo test PASSED."
                print(message)
                results[provider_name] = {"status": "PASSED", "message": message}
            else:
                message = f"  {provider_name} JSON echo test FAILED: Unexpected response {response_json}"
                print(message)
                results[provider_name] = {"status": "FAILED", "message": message}

        except ValueError as e:
            message = f"  {provider_name} provider initialization FAILED: {e}"
            print(message)
            results[provider_name] = {"status": "FAILED", "message": message}
        except Exception as e:
            message = f"  {provider_name} JSON echo test FAILED: {e}"
            print(message)
            results[provider_name] = {"status": "FAILED", "message": message}
        finally:
            # Restore original base_url if it was overridden
            if base_url_override and original_base_url is not None:
                config['providers'][provider_name]['base_url'] = original_base_url
    return results

