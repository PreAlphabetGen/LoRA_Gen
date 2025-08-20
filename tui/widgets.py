from textual.widgets import Header, Footer, Static
from textual.containers import Container
from textual.app import ComposeResult


class CustomHeader(Static):
    def __init__(self, tui_state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tui_state = tui_state
        self.tui_state.add_observer(self) # Register self as an observer

    def compose(self) -> ComposeResult:
        with Container(id="custom-header-container"):
            yield Static("Marcus Dataset Builder", classes="app-title")
            with Container(id="header-info"):
                self.provider_health_static = Static(f"Provider Health: {self.tui_state.provider_health}")
                self.approved_counter_static = Static(f"Approved: {self.tui_state.approved_count}")
                self.chunks_status_static = Static(f"Chunks: {self.tui_state.chunk_status}")
                self.throughput_static = Static(f"Throughput: {self.tui_state.throughput}")
                yield self.provider_health_static
                yield self.approved_counter_static
                yield self.chunks_status_static
                yield self.throughput_static

    def on_provider_health_changed(self, new_value) -> None:
        self.provider_health_static.update(f"Provider Health: {new_value}")

    def on_approved_count_changed(self, new_value) -> None:
        self.approved_counter_static.update(f"Approved: {new_value}")

    def on_chunk_status_changed(self, new_value) -> None:
        self.chunks_status_static.update(f"Chunks: {new_value}")

    def on_throughput_changed(self, new_value) -> None:
        self.throughput_static.update(f"Throughput: {new_value}")

class CustomFooter(Static):
    def compose(self) -> ComposeResult:
        yield Static("F1 Help | Space Pause/Resume | A Approve | R Reject | E Edit | P Provider Tests", classes="footer-info")