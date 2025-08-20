from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label

class EditSampleModal(ModalScreen):
    """A modal screen for editing a sample's JSON payload."""

    BINDINGS = [
        ("escape", "app.pop_screen", "Close"),
    ]

    def __init__(self, sample_id: int, current_payload_json: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sample_id = sample_id
        self.current_payload_json = current_payload_json

    def compose(self) -> ComposeResult:
        with Vertical(id="edit_modal_dialog"):
            yield Label(f"Editing Sample ID: {self.sample_id}")
            yield Label("Edit JSON Payload:")
            self.json_input = Input(value=self.current_payload_json, classes="json-input")
            yield self.json_input
            with Horizontal():
                yield Button("Save", variant="primary", id="save_edit_button")
                yield Button("Cancel", id="cancel_edit_button")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save_edit_button":
            # Dismiss the modal and return the new value
            self.dismiss(self.json_input.value)
        elif event.button.id == "cancel_edit_button":
            # Dismiss the modal and return None to indicate cancellation
            self.dismiss(None)
