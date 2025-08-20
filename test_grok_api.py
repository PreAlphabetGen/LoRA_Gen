import os
from xai_sdk import Client
from xai_sdk.chat import user
import dotenv

# Load environment variables from .env file
dotenv.load_dotenv()

api_key = os.getenv("GROK_API_KEY")
model_name = "grok-4-latest" # Using the model that worked in curl

print(f"--- Testing Grok API ---")
print(f"API Key from .env: {api_key[:4]}...{api_key[-4:]}" if api_key else "API Key not found in .env")
print(f"Model to use: {model_name}")

if not api_key:
    print("GROK_API_KEY not found in .env. Please set it.")
else:
    try:
        client = Client(api_key=api_key)
        print("xai_sdk Client initialized successfully.")

        chat = client.chat.create(model=model_name)
        chat.append(user("Say 'hello'"))
        response = chat.sample()
        
        print(f"Grok API Response: {response.content}")
        print("Grok API test PASSED.")

    except Exception as e:
        print(f"Grok API test FAILED: {e}")
