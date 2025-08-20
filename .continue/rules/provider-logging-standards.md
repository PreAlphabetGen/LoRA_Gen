---
globs: '["providers/*.py"]'
---

All providers should use the class-level logger from BaseProvider and follow this format:
- Info logs: f"{ProviderName} Request/Response - Task: {task}, [Additional Info]"
- Error logs: f"Error in {ProviderName}: {detailed_error_message}"