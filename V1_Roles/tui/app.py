from textual.app import App, ComposeResult
import logging
from textual.widgets import Input, Button, TabbedContent, TabPane, RichLog
from utils.tui_logger import setup_tui_logging
from tui.panels import DashboardPanel, ProvidersPanel, RolesPanel, ChunkerPanel, ReviewQueuePanel, LogsPanel
from tui.widgets import CustomHeader, CustomFooter
from tui.modals import EditSampleModal
from utils.app_context import app_context
from utils.doctor import pipeline_doctor
from store.db import get_db_connection, create_tables
# Import the refactored core logic functions
from cli.main import do_ingest, do_chunk, do_run, do_export, do_audit, do_verify
import yaml
import os
import json
import asyncio

class MarcusApp(App):
    """The main Textual application for the Marcus Dataset Builder."""

    CSS_PATH = "tui.tcss"
    BINDINGS = [
        ("f1", "help", "Help"),
        ("space", "toggle_pause", "Pause/Resume"),
        ("a", "approve", "Approve"),
        ("r", "reject", "Reject"),
        ("e", "edit", "Edit"),
        ("p", "provider_tests", "Provider Tests"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Import TUIState here to avoid circular dependency at module level
        from tui.state import TUIState
        self.tui_state = TUIState()
        app_context.tui_state = self.tui_state

        # Initialize database tables on startup
        conn = get_db_connection()
        create_tables(conn)
        conn.close()

    def compose(self) -> ComposeResult:
        """Create child widgets for the app."""
        yield CustomHeader(self.tui_state)
        with TabbedContent(initial="tab_dashboard"):
            with TabPane("Dashboard", id="tab_dashboard"):
                yield DashboardPanel(self.tui_state)
            with TabPane("Providers", id="tab_providers"):
                yield ProvidersPanel(self.tui_state)
            with TabPane("Roles", id="tab_roles"):
                yield RolesPanel(self.tui_state)
            with TabPane("Chunker", id="tab_chunker"):
                yield ChunkerPanel()
            with TabPane("Review Queue", id="tab_review_queue"):
                yield ReviewQueuePanel()
            with TabPane("Logs", id="tab_logs"):
                log_panel = LogsPanel()
                # Defer the logger setup until after the widget is composed
                self.call_after_refresh(lambda: setup_tui_logging(log_panel.log_display))
                yield log_panel
        yield CustomFooter()

    def on_mount(self) -> None:
        """Called when the app is mounted."""
        from orchestrator.runner import Runner
        runner_instance = Runner(tui_state=self.tui_state)
        app_context.runner = runner_instance
        asyncio.create_task(runner_instance.run())
        logging.info("TUI App Mounted and Runner started.")

    def action_toggle_pause(self) -> None:
        """Pause or resume the background data generation runner."""
        if app_context.runner:
            if app_context.runner._paused:
                app_context.runner.resume()
                self.notify("Runner resumed.")
            else:
                app_context.runner.pause()
                self.notify("Runner paused.")

    def _get_review_panel(self) -> ReviewQueuePanel | None:
        """Safely gets the ReviewQueuePanel instance."""
        try:
            return self.query_one(ReviewQueuePanel)
        except Exception:
            return None

    async def action_approve(self) -> None:
        """Approve the currently selected sample in the Review Queue."""
        review_panel = self._get_review_panel()
        if not review_panel or review_panel.selected_sample_id is None:
            self.notify("No sample selected for approval.", severity="warning")
            return

        sample_id = review_panel.selected_sample_id
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("UPDATE samples SET tier = 'gold', approved = 1 WHERE sample_id = ?", (sample_id,))
            conn.commit()
            self.tui_state.increment_approved_count()
            self.notify(f"Sample {sample_id} approved.")
            review_panel.refresh_samples()
        except Exception as e:
            self.notify(f"Error approving sample {sample_id}: {e}", severity="error")
        finally:
            conn.close()

    async def action_reject(self) -> None:
        """Reject the currently selected sample in the Review Queue."""
        review_panel = self._get_review_panel()
        if not review_panel or review_panel.selected_sample_id is None:
            self.notify("No sample selected for rejection.", severity="warning")
            return

        sample_id = review_panel.selected_sample_id
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("UPDATE samples SET tier = 'rejected', approved = 0 WHERE sample_id = ?", (sample_id,))
            conn.commit()
            self.notify(f"Sample {sample_id} rejected.")
            review_panel.refresh_samples()
        except Exception as e:
            self.notify(f"Error rejecting sample {sample_id}: {e}", severity="error")
        finally:
            conn.close()

    async def action_edit(self) -> None:
        """Open a modal to edit the currently selected sample."""
        review_panel = self._get_review_panel()
        if not review_panel or review_panel.selected_sample_id is None:
            self.notify("No sample selected for editing.", severity="warning")
            return

        sample_id = review_panel.selected_sample_id
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT payload_json FROM samples WHERE sample_id = ?", (sample_id,))
            result = cursor.fetchone()
            if not result:
                self.notify(f"Sample {sample_id} not found.", severity="error")
                return
            
            current_payload_json = result['payload_json']
            
            def check_edited_payload(edited_json: str | None):
                """Callback to handle the result from the modal."""
                if edited_json is not None:
                    self._save_edited_sample(sample_id, edited_json)

            self.push_screen(EditSampleModal(sample_id, current_payload_json), check_edited_payload)

        except Exception as e:
            self.notify(f"Error fetching sample {sample_id} for editing: {e}", severity="error")
        finally:
            conn.close()

    def _save_edited_sample(self, sample_id: int, edited_payload_json: str):
        """Save the edited JSON payload to the database."""
        conn = get_db_connection()
        try:
            json.loads(edited_payload_json) # Validate JSON format
            cursor = conn.cursor()
            cursor.execute("UPDATE samples SET payload_json = ? WHERE sample_id = ?", (edited_payload_json, sample_id))
            conn.commit()
            self.notify(f"Sample {sample_id} updated successfully.")
            if review_panel := self._get_review_panel():
                review_panel.refresh_samples()
        except json.JSONDecodeError:
            self.notify("Error: Edited content is not valid JSON. Changes not saved.", severity="error")
        except Exception as e:
            self.notify(f"Error saving edited sample {sample_id}: {e}", severity="error")
        finally:
            conn.close()

    async def action_provider_tests(self) -> None:
        """Run diagnostic tests for all configured providers."""
        self.notify("Running all provider tests...")
        results = await asyncio.to_thread(pipeline_doctor)
        for provider, result in results.items():
            self.notify(f"Test {provider}: {result.get('status', 'UNKNOWN')} - {result.get('message', 'No message.')}")

    async def action_help(self) -> None:
        """Display a help notification."""
        self.notify("Help: [F1] Help | [Space] Pause/Resume | [A] Approve | [R] Reject | [E] Edit | [P] Provider Tests | [Q] Quit")

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses from various panels."""
        button_id = event.button.id
        
        if button_id and button_id.startswith("test_"):
            provider_name = button_id.replace("test_", "").replace("_button", "")
            self.notify(f"Testing {provider_name}...")
            
            api_key = self.query_one(f"#{provider_name}_api_key_input", Input).value
            base_url = self.query_one(f"#{provider_name}_base_url_input", Input).value
            model_name = self.query_one(f"#{provider_name}_model_name_input", Input).value

            results = await asyncio.to_thread(
                pipeline_doctor,
                provider_to_test=provider_name,
                api_key_override=api_key,
                model_name_override=model_name,
                base_url_override=base_url
            )
            
            result = results.get(provider_name, {})
            self.notify(f"Test {provider_name}: {result.get('status', 'UNKNOWN')} - {result.get('message', 'No message.')}")

        elif button_id == "save_roles_button":
            self._save_role_configurations()

        # --- NEW: Handle CLI command buttons ---
        elif button_id == "run_ingest_button":
            self.notify("Starting ingest process...")
            await asyncio.to_thread(do_ingest, 'input_data/')
            self.notify("Ingest process finished.")
        
        elif button_id == "run_chunk_button":
            self.notify("Starting chunking process...")
            await asyncio.to_thread(do_chunk)
            self.notify("Chunking process finished.")

        elif button_id == "run_all_button":
            self.notify("Starting full pipeline run...")
            # This is a long-running task, so we just start it.
            # The runner is already running, we just need to ensure jobs are there.
            # A better approach might be to trigger a re-check in the runner.
            # For now, we assume ingest/chunk have been run.
            self.notify("Runner will process pending jobs.")

        elif button_id == "run_export_button":
            self.notify("Starting export process...")
            await asyncio.to_thread(do_export)
            self.notify("Export process finished.")

        elif button_id == "run_audit_button":
            self.notify("Starting audit...")
            await asyncio.to_thread(do_audit)
            self.notify("Audit finished.")

        elif button_id == "run_verify_button":
            self.notify("Starting verification...")
            await asyncio.to_thread(do_verify)
            self.notify("Verification finished.")

    def _save_role_configurations(self):
        """Save the role configurations from the UI back to the config file."""
        self.notify("Saving role configurations...")
        config_path = 'config.yaml'
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
        except FileNotFoundError:
            self.notify(f"Error: {config_path} not found.", severity="error")
            return

        roles = ["questioner", "writer", "critic", "rewriter", "redteam"]
        for role in roles:
            try:
                provider = self.query_one(f"#{role}_provider_input", Input).value
                temp = float(self.query_one(f"#{role}_temp_input", Input).value)
                top_p = float(self.query_one(f"#{role}_top_p_input", Input).value)

                config['roles'][role]['provider'] = provider
                config['roles'][role]['temperature'] = temp
                config['roles'][role]['top_p'] = top_p
            except (ValueError, KeyError) as e:
                self.notify(f"Invalid input for role '{role}'. Please check values. Error: {e}", severity="error")
                return

        try:
            with open(config_path, 'w') as f:
                yaml.safe_dump(config, f)
            self.notify("Role configurations saved successfully.")
        except Exception as e:
            self.notify(f"Error saving config: {e}", severity="error")

if __name__ == "__main__":
    app = MarcusApp()
    app.run()
