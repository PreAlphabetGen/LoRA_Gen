#!/usr/bin/env python3

from textual.app import App, ComposeResult
from textual.widgets import Static, Button, TabbedContent, TabPane
from textual.containers import Vertical
import sys
import traceback

# Simple test panels that don't depend on external modules
class DebugDashboard(Vertical):
    def compose(self) -> ComposeResult:
        try:
            yield Static("=== Debug Dashboard ===")
            yield Static("If you see this, the Dashboard tab is working")
            yield Static("Provider Health: Unknown")
            yield Static("Chunks: 0 pending")
            yield Button("Test Dashboard")
        except Exception as e:
            yield Static(f"Dashboard Error: {e}")

class DebugProviders(Vertical):
    def compose(self) -> ComposeResult:
        try:
            from textual.widgets import Input
            yield Static("=== Debug Providers ===")
            yield Static("OpenAI:")
            yield Input(placeholder="API Key", id="openai_key")
            yield Button("Test OpenAI")
            yield Static("---")
            yield Static("Anthropic:")
            yield Input(placeholder="API Key", id="anthropic_key") 
            yield Button("Test Anthropic")
        except Exception as e:
            yield Static(f"Providers Error: {e}")
            print(f"Providers compose error: {e}")
            traceback.print_exc()

class DebugChunker(Vertical):
    def compose(self) -> ComposeResult:
        try:
            from textual.widgets import TextArea, Input
            yield Static("=== Debug Chunker ===")
            yield Static("Questions per chunk:")
            yield Input(value="8", id="questions_input")
            yield Static("Text to chunk:")
            yield TextArea("Enter your text here...", id="text_area")
            yield Button("Chunk Text")
        except Exception as e:
            yield Static(f"Chunker Error: {e}")
            print(f"Chunker compose error: {e}")
            traceback.print_exc()

class DebugReview(Vertical):
    def compose(self) -> ComposeResult:
        try:
            yield Static("=== Debug Review Queue ===")
            yield Static("No chunks available for review")
            yield Button("Refresh")
        except Exception as e:
            yield Static(f"Review Error: {e}")

class DebugLogs(Vertical):
    def compose(self) -> ComposeResult:
        try:
            from textual.widgets import RichLog
            yield Static("=== Debug Logs ===")
            log_display = RichLog()
            log_display.write("Debug log initialized")
            log_display.write("If you see this, logging widget works")
            yield log_display
            yield Button("Test Log")
        except Exception as e:
            yield Static(f"Logs Error: {e}")
            print(f"Logs compose error: {e}")

class DebugMarcusApp(App):
    """Debug version with minimal dependencies"""
    
    CSS = """
    TabbedContent {
        height: 1fr;
    }
    TabPane {
        padding: 1;
    }
    Static {
        margin: 0 0 1 0;
    }
    Button {
        width: 100%;
        margin: 1 0;
    }
    """

    def compose(self) -> ComposeResult:
        print("=== DEBUG: Starting compose ===")
        
        try:
            # Simple header
            yield Static("Marcus Dataset Builder - DEBUG MODE")
            
            print("=== DEBUG: Creating TabbedContent ===")
            with TabbedContent(initial="tab_dashboard"):
                print("=== DEBUG: Creating Dashboard tab ===")
                with TabPane("Dashboard", id="tab_dashboard"):
                    yield DebugDashboard()
                
                print("=== DEBUG: Creating Providers tab ===") 
                with TabPane("Providers", id="tab_providers"):
                    yield DebugProviders()
                
                print("=== DEBUG: Creating Chunker tab ===")
                with TabPane("Chunker", id="tab_chunker"):  
                    yield DebugChunker()
                
                print("=== DEBUG: Creating Review tab ===")
                with TabPane("Review Queue", id="tab_review"):
                    yield DebugReview()
                
                print("=== DEBUG: Creating Logs tab ===")
                with TabPane("Logs", id="tab_logs"):
                    yield DebugLogs()
            
            print("=== DEBUG: Compose complete ===")
            
        except Exception as e:
            print(f"=== DEBUG: Compose failed: {e} ===")
            traceback.print_exc()
            yield Static(f"App failed to compose: {e}")

    def on_mount(self) -> None:
        print("=== DEBUG: App mounted ===")
        self.notify("Debug app mounted - check tabs!")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        print(f"=== DEBUG: Button pressed: {event.button.id} ===")
        self.notify(f"Button works: {event.button.id}")

if __name__ == "__main__":
    print("=== Starting Debug Marcus App ===")
    app = DebugMarcusApp()
    app.run()