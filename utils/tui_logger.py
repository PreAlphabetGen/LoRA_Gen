import logging
from textual.widgets import RichLog

class TUIHandler(logging.Handler):
    def __init__(self, rich_log_widget: RichLog):
        super().__init__()
        self.rich_log_widget = rich_log_widget

    def emit(self, record):
        msg = self.format(record)
        self.rich_log_widget.write(msg)

def setup_tui_logging(rich_log_widget: RichLog):
    root_logger = logging.getLogger()
    # Clear all existing handlers to ensure no duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Set the overall level for the root logger
    root_logger.setLevel(logging.DEBUG)

    # --- File Handler (for detailed debug logs) ---
    log_file = 'debug.log'
    # Use 'w' mode to overwrite the log file on each run, keeping it clean
    file_handler = logging.FileHandler(log_file, mode='w')
    file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(funcName)s - %(message)s')
    file_handler.setFormatter(file_formatter)
    file_handler.setLevel(logging.DEBUG)  # Capture everything in the file
    root_logger.addHandler(file_handler)

    # --- TUI Handler (for displaying logs in the UI) ---
    tui_handler = TUIHandler(rich_log_widget)
    # Use a simpler format for the TUI for better readability
    tui_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    tui_handler.setFormatter(tui_formatter)
    tui_handler.setLevel(logging.INFO)  # Show INFO level and above in the TUI
    root_logger.addHandler(tui_handler)