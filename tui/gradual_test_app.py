#!/usr/bin/env python3

from textual.app import App, ComposeResult
from textual.widgets import Static, Button, TabbedContent, TabPane, Input, ProgressBar
from textual.containers import Vertical, Horizontal, Container
import traceback
import os

# Test each panel type one by one
class TestDashboardPanel(Vertical):
    """Test the dashboard functionality"""
    def compose(self) -> ComposeResult:
        try:
            yield Static("## Dashboard", classes="panel-title")
            yield ProgressBar(total=100, show_eta=False)
            yield Static("Last Errors: None")
            yield Static("Chunks: Pending: 0 | Done: 0")
            yield Static("Throughput: 0.0 items/min")
            yield Button("Refresh Dashboard", id="refresh_dashboard")
        except Exception as e:
            yield Static(f"Dashboard Error: {e}")
            print(f"Dashboard error: {e}")

class TestProvidersPanel(Vertical):
    """Test the providers panel"""
    def compose(self) -> ComposeResult:
        try:
            yield Static("## Providers", classes="panel-title")
            
            # Test with just one provider first
            providers = ["openai"]  # Start with just one
            
            for provider_name in providers:
                yield Static(f"### {provider_name.capitalize()}")
                yield Input(
                    placeholder=f"{provider_name.upper()}_API_KEY", 
                    id=f"{provider_name}_api_key_input",
                    password=True
                )
                yield Input(
                    placeholder="Model Name", 
                    id=f"{provider_name}_model_name_input"
                )
                yield Button(
                    f"Test {provider_name.capitalize()}", 
                    id=f"test_{provider_name}_button"
                )
            yield Button("Test All Providers", id="test_all_providers")
            
        except Exception as e:
            yield Static(f"Providers Error: {e}")
            print(f"Providers error: {e}")
            traceback.print_exc()

class TestChunkerPanel(Vertical):
    """Test the chunker panel - without external dependencies first"""
    def compose(self) -> ComposeResult:
        try:
            yield Static("## Manual Chunker", classes="panel-title")
            
            with Horizontal():
                yield Static("Questions for New Chunks:")
                yield Input(value="8", id="min_questions_input")
            
            # Try TextArea
            try:
                from textual.widgets import TextArea
                yield TextArea("Sample text to chunk...", id="chunk_text_area")
            except Exception as e:
                yield Static(f"TextArea not available: {e}")
                yield Input("Sample text (TextArea failed)", id="text_input_fallback")
            
            with Horizontal():
                yield Button("Auto-Chunk", id="auto_chunk_button")
                yield Button("Save Text", id="save_source_text_button")
                
        except Exception as e:
            yield Static(f"Chunker Error: {e}")
            print(f"Chunker error: {e}")
            traceback.print_exc()

class TestReviewPanel(Vertical):
    """Test the review panel - without database first"""
    def compose(self) -> ComposeResult:
        try:
            yield Static("## Provider Output Review", classes="panel-title")
            
            with Horizontal():
                # Left side
                with Vertical():
                    yield Static("Chunks Ready for Review")
                    # Try DataTable
                    try:
                        from textual.widgets import DataTable
                        table = DataTable()
                        table.add_columns("Chunk ID", "Status", "Preview")
                        table.add_row("1", "Pending", "Sample chunk...")
                        yield table
                    except Exception as e:
                        yield Static(f"DataTable failed: {e}")
                        yield Static("Sample chunk 1 - Pending")
                
                # Right side
                with Vertical():
                    yield Static("Select a chunk to see outputs")
                    yield Static("Sample provider output would go here")
                    
        except Exception as e:
            yield Static(f"Review Error: {e}")
            print(f"Review error: {e}")
            traceback.print_exc()

class TestLogsPanel(Vertical):
    """Test the logs panel"""
    def compose(self) -> ComposeResult:
        try:
            yield Static("## Logs & Commands", classes="panel-title")
            
            # Try RichLog
            try:
                from textual.widgets import RichLog
                log = RichLog(highlight=True, wrap=True)
                log.write("Sample log entry 1")
                log.write("Sample log entry 2") 
                yield log
            except Exception as e:
                yield Static(f"RichLog failed: {e}")
                yield Static("Log entry 1")
                yield Static("Log entry 2")
            
            with Horizontal():
                yield Button("Ingest", id="run_ingest_button")
                yield Button("Chunk", id="run_chunk_button")
                yield Button("Export", id="run_export_button")
                
        except Exception as e:
            yield Static(f"Logs Error: {e}")
            print(f"Logs error: {e}")
            traceback.print_exc()

class GradualTestApp(App):
    """Test app - enable one panel at a time"""
    
    CSS = """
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
        margin: 1 0;
    }
    
    Input {
        margin: 0 0 1 0;
    }
    """

    def compose(self) -> ComposeResult:
        yield Static("Marcus TUI - Gradual Test")
        
        with TabbedContent(initial="tab_dashboard"):
            # Enable panels one by one - comment out the ones that break
            
            with TabPane("Dashboard", id="tab_dashboard"):
                yield TestDashboardPanel()
            
            with TabPane("Providers", id="tab_providers"):
                yield TestProvidersPanel()
            
            with TabPane("Chunker", id="tab_chunker"):
                yield TestChunkerPanel()
                
            with TabPane("Review", id="tab_review"):
                yield TestReviewPanel()
                
            with TabPane("Logs", id="tab_logs"):
                yield TestLogsPanel()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.notify(f"Button clicked: {event.button.id}")
        print(f"Button event: {event.button.id}")

    def on_mount(self) -> None:
        self.notify("Gradual test app loaded!")
        print("=== Gradual test app mounted ===")

if __name__ == "__main__":
    print("Starting gradual test...")
    app = GradualTestApp()
    app.run()