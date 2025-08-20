#!/usr/bin/env python3

from textual.app import App, ComposeResult
from textual.widgets import Static, Button, TabbedContent, TabPane
from textual.containers import Vertical

class SimplePanel(Vertical):
    """Simple panel with safe IDs"""
    def __init__(self, panel_number: int, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.panel_number = panel_number

    def compose(self) -> ComposeResult:
        yield Static(f"=== Panel {self.panel_number} ===")
        yield Static(f"This is panel number {self.panel_number}")
        yield Static("✓ Panel is rendering correctly")
        yield Button(f"Button {self.panel_number}", id=f"btn_{self.panel_number}")
        yield Static("---")
        for i in range(3):
            yield Static(f"Content line {i+1}")

class SimpleTUI(App):
    """Absolutely minimal TUI test"""
    
    def compose(self) -> ComposeResult:
        yield Static("=== MARCUS TUI TEST ===")
        
        with TabbedContent():
            with TabPane("Panel 1"):
                yield SimplePanel(1)
                
            with TabPane("Panel 2"):
                yield SimplePanel(2)
                
            with TabPane("Panel 3"):
                yield SimplePanel(3)
                
            with TabPane("Dashboard"):
                yield Static("=== DASHBOARD TEST ===")
                yield Static("Provider Status: OK")
                yield Static("Chunks: 0")
                yield Button("Refresh", id="refresh_btn")
                
            with TabPane("Form"):
                from textual.widgets import Input
                yield Static("=== FORM TEST ===")
                yield Input(placeholder="Test input")
                yield Button("Submit", id="submit_btn")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.notify(f"✓ Button {event.button.id} clicked!")

    def on_mount(self) -> None:
        self.notify("✓ App loaded successfully!")

if __name__ == "__main__":
    app = SimpleTUI()
    app.run()