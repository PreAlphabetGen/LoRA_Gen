from tui.state import TUIState

class AppContext:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AppContext, cls).__new__(cls)
            
            cls._instance._runner = None # Initialize _runner to None
        return cls._instance

    @property
    def runner(self):
        if self._runner is None:
            # This should ideally be set by the main CLI entry point
            # If accessed before being set, it indicates a potential issue
            raise RuntimeError("Runner not initialized in AppContext. It should be set by cli/main.py.")
        return self._runner

    @runner.setter
    def runner(self, value):
        self._runner = value

app_context = AppContext()