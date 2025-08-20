#!/usr/bin/env python3

from textual.app import App, ComposeResult
from textual.widgets import Static, Button, TabbedContent, TabPane
from textual.containers import Vertical, Horizontal

class DiagnosticPanel(Vertical):
    """Simple panel that definitely shows content"""
    def __init__(self, name: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.panel_name = name

    def compose(self) -> ComposeResult:
        yield Static(f"=== {self.panel_name} Panel ===", classes="panel-title")
        yield Static(f"This is the {self.panel_name} panel content")
        yield Static("If you can see this, the panel is working!")
        yield Button(f"Test Button - {self.panel_name}", id=f"test_{self.panel_name.lower().replace(' ', '_')}")
        yield Static("---")
        yield Static("More content to verify scrolling works")
        for i in range(5):
            yield Static(f"Line {i+1} of test content")

class DiagnosticApp(App):
    """Minimal diagnostic app to test TUI functionality"""
    
    CSS = """
    Screen {
        background: $surface;
    }
    
    .panel-title {
        text-style: bold;
        color: $primary;
        text-align: center;
        padding: 1 0;
        border-bottom: thick $primary;
        margin-bottom: 1;
    }
    
    TabbedContent {
        height: 1fr;
    }
    
    TabPane {
        padding: 1;
    }
    
    Button {
        width: 100%;
        margin: 1 0;
    }
    """

    def compose(self) -> ComposeResult:
        """Create the diagnostic interface"""
        yield Static("Marcus TUI Diagnostic Tool", classes="panel-title")
        
        with TabbedContent():
            with TabPane("Test 1", id="tab1"):
                yield DiagnosticPanel("Test 1")
                
            with TabPane("Test 2", id="tab2"):
                yield DiagnosticPanel("Test 2")
                
            with TabPane("Test 3", id="tab3"):
                yield DiagnosticPanel("Test 3")
                
            with TabPane("Dashboard Test", id="dashboard_test"):
                yield Static("=== Dashboard Test ===", classes="panel-title")
                yield Static("Provider Health: Testing")
                yield Static("Approved Count: 0")
                yield Static("Chunk Status: No chunks")
                yield Static("Throughput: 0.0 items/min")
                yield Button("Refresh Dashboard")
                
            with TabPane("Simple Form", id="form_test"):
                yield Static("=== Form Test ===", classes="panel-title")
                from textual.widgets import Input
                yield Static("API Key:")
                yield Input(placeholder="Enter API key here")
                yield Static("Model Name:")
                yield Input(placeholder="Enter model name")
                yield Button("Test Connection")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses"""
        self.notify(f"Button pressed: {event.button.id}")
        self.notify("If you see this, event handling works!")

    def on_mount(self) -> None:
        """Called when app starts"""
        self.notify("Diagnostic app mounted successfully!")

if __name__ == "__main__":
    app = DiagnosticApp()
    app.run()