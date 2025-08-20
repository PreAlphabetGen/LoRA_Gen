class TUIState:
    def __init__(self):
        self._observers = []
        self.provider_health = {}
        self.approved_count = 0
        self.chunk_status = {"pending": 0, "in_progress": 0, "done": 0, "failed": 0}
        self.throughput = 0.0
        self.api_keys = {}
        self.role_provider_mapping = {}
        self.generation_params = {}
        self.provider_model_names = {}
        self.provider_base_urls = {}
        self.logs = []
        self.overall_progress = 0
        self.last_errors = "None"


    def add_observer(self, observer):
        if observer not in self._observers:
            self._observers.append(observer)

    def remove_observer(self, observer):
        if observer in self._observers:
            self._observers.remove(observer)

    def _notify_observers(self, attribute_name, new_value):
        for observer in self._observers:
            if hasattr(observer, f"on_{attribute_name}_changed"):
                getattr(observer, f"on_{attribute_name}_changed")(new_value)

    def update_provider_health(self, provider: str, status: str):
        self.provider_health[provider] = status
        self._notify_observers("provider_health", self.provider_health)

    def increment_approved_count(self):
        self.approved_count += 1
        self._notify_observers("approved_count", self.approved_count)

    def update_chunk_status(self, status_type: str, count: int):
        if status_type in self.chunk_status:
            self.chunk_status[status_type] = count
            self._notify_observers("chunk_status", self.chunk_status)

    def update_throughput(self, value: float):
        self.throughput = value
        self._notify_observers("throughput", self.throughput)

    def set_api_key(self, provider: str, key: str):
        self.api_keys[provider] = key
        self._notify_observers("api_keys", self.api_keys)

    def map_role_to_provider(self, role: str, provider: str):
        self.role_provider_mapping[role] = provider
        self._notify_observers("role_provider_mapping", self.role_provider_mapping)

    def set_generation_params(self, role: str, params: dict):
        self.generation_params[role] = params
        self._notify_observers("generation_params", self.generation_params)

    def update_provider_model_name(self, provider: str, model_name: str):
        self.provider_model_names[provider] = model_name
        self._notify_observers("provider_model_names", self.provider_model_names)

    def update_provider_base_url(self, provider: str, base_url: str):
        self.provider_base_urls[provider] = base_url
        self._notify_observers("provider_base_urls", self.provider_base_urls)

    def add_log_entry(self, entry: str):
        self.logs.append(entry)
        self._notify_observers("logs", self.logs)

    def update_overall_progress(self, value: int):
        self.overall_progress = value
        self._notify_observers("overall_progress", self.overall_progress)

    def update_last_errors(self, value: str):
        self.last_errors = value
        self._notify_observers("last_errors", self.last_errors)