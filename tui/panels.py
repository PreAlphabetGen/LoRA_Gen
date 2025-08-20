import hashlib
from chunker.chunker import chunk_text, create_manual_chunk
import os
from store.db import get_db_connection
from store.artifacts import ArtifactStore
import json
import logging
import yaml
from textual.widgets import Static, ProgressBar, Input, Button, RichLog, TextArea, DataTable
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.reactive import reactive
from textual.app import ComposeResult
from utils.app_context import app_context

# Helper to convert Textual's (row, column) selection into a flat character index
def get_char_index_from_row_col(text, row, col):
    """
    Calculates the character index in a multiline string from a row and column.
    """
    if not isinstance(text, str):
        raise TypeError("Input 'text' must be a string.")
    lines = text.splitlines(True) # Keep line endings for accurate indexing
    if row < 0 or row >= len(lines):
        return -1
    if col < 0 or col > len(lines[row]):
        return -1
    char_index = sum(len(line) for line in lines[:row])
    char_index += col
    return char_index

class DashboardPanel(VerticalScroll):
    """
    The main dashboard panel, displaying overall progress and key metrics.
    Reacts to changes in the global TUIState.
    """
    def __init__(self, tui_state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tui_state = tui_state

    # Reactive properties that will automatically update the UI when changed
    overall_progress = reactive(0)
    last_errors = reactive("None")
    chunk_status_display = reactive("Pending: 0 | In Progress: 0 | Done: 0 | Failed: 0")
    throughput_display = reactive("Throughput: 0.0 items/min")

    def compose(self) -> ComposeResult:
        yield Static("## Dashboard", classes="panel-title")
        self.progress_bar = ProgressBar(total=100, id="overall-progress")
        self.errors_static = Static(f"Last Errors: {self.last_errors}", id="last-errors")
        self.chunk_status_static = Static(self.chunk_status_display, id="chunk-status-display")
        self.throughput_static = Static(self.throughput_display, id="throughput-display")
        yield self.progress_bar
        yield self.errors_static
        yield self.chunk_status_static
        yield self.throughput_static

    def on_mount(self) -> None:
        self.tui_state.add_observer(self) # Register with the state manager

    def on_unmount(self) -> None:
        self.tui_state.remove_observer(self) # Clean up observer registration

    # Observer methods called by TUIState when data changes
    def on_overall_progress_changed(self, new_value):
        self.progress_bar.progress = new_value

    def on_last_errors_changed(self, new_value):
        self.errors_static.update(f"Last Errors: {new_value}")

    def on_chunk_status_changed(self, new_value):
        status_str = f"Pending: {new_value['pending']} | In Progress: {new_value['in_progress']} | Done: {new_value['done']} | Failed: {new_value['failed']}"
        self.chunk_status_display = status_str
        self.chunk_status_static.update(self.chunk_status_display)

    def on_throughput_changed(self, new_value):
        self.throughput_display = f"Throughput: {new_value:.2f} items/min"
        self.throughput_static.update(self.throughput_display)


class ProvidersPanel(VerticalScroll):
    """
    Panel for configuring API keys, base URLs, and model names for each AI provider.
    """
    def __init__(self, tui_state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tui_state = tui_state

    def compose(self) -> ComposeResult:
        yield Static("## Providers", classes="panel-title")
        
        config_path = 'config.yaml'
        config = {}
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
        except FileNotFoundError:
            logging.error(f"Config file not found at {config_path}")

        providers = ["gemini", "anthropic", "openai", "deepseek", "grok"]
        for provider_name in providers:
            provider_config = config.get('providers', {}).get(provider_name, {})
            model_name = provider_config.get('model', '')
            api_key_env_var = f"{provider_name.upper()}_API_KEY"
            api_key = os.getenv(api_key_env_var, '')
            base_url = provider_config.get('base_url', '')

            yield Static(f"### {provider_name.capitalize()}")
            yield Input(placeholder=f"{api_key_env_var}", id=f"{provider_name}_api_key_input", value=api_key, classes="provider-input", password=True)
            yield Input(placeholder="Base URL (optional)", id=f"{provider_name}_base_url_input", value=base_url, classes="provider-input")
            yield Input(placeholder="Model Name (optional)", id=f"{provider_name}_model_name_input", value=model_name, classes="provider-input")
            yield Button(f"Test {provider_name.capitalize()}", id=f"test_{provider_name}_button", classes="test-button")

    def on_input_changed(self, event: Input.Changed) -> None:
        # Update the global state when an input field changes
        provider_name = event.input.id.split('_')[0]
        if event.input.id.endswith("_api_key_input"):
            self.tui_state.set_api_key(provider_name, event.value)
        elif event.input.id.endswith("_base_url_input"):
            self.tui_state.update_provider_base_url(provider_name, event.value)
        elif event.input.id.endswith("_model_name_input"):
            self.tui_state.update_provider_model_name(provider_name, event.value)


class RolesPanel(VerticalScroll):
    """
    Panel for mapping AI roles to providers and tuning generation parameters.
    """
    def __init__(self, tui_state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tui_state = tui_state

    def compose(self) -> ComposeResult:
        yield Static("## Roles", classes="panel-title")
        
        config_path = 'config.yaml'
        config = {}
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
        except FileNotFoundError:
            logging.error(f"Config file not found at {config_path}")

        roles = ["questioner", "writer", "critic", "rewriter", "redteam"]
        for role in roles:
            role_config = config.get('roles', {}).get(role, {})
            provider = role_config.get('provider', '')
            temperature = str(role_config.get('temperature', ''))
            top_p = str(role_config.get('top_p', ''))
            
            yield Static(f"### {role.capitalize()}")
            yield Input(placeholder=f"Provider for {role}", id=f"{role}_provider_input", value=provider, classes="role-input")
            yield Input(placeholder=f"Temperature for {role}", id=f"{role}_temp_input", value=temperature, classes="role-input")
            yield Input(placeholder=f"Top_p for {role}", id=f"{role}_top_p_input", value=top_p, classes="role-input")
            
        yield Button("Save Role Configurations", id="save_roles_button", classes="save-button")

    def on_input_changed(self, event: Input.Changed) -> None:
        # Update the global state when an input field changes
        role_name = event.input.id.split('_')[0]
        if event.input.id.endswith("_provider_input"):
            self.tui_state.map_role_to_provider(role_name, event.value)
        else:
            params = self.tui_state.generation_params.get(role_name, {})
            if event.input.id.endswith("_temp_input"):
                try:
                    params['temperature'] = float(event.value) if event.value else None
                except ValueError:
                    pass
            elif event.input.id.endswith("_top_p_input"):
                try:
                    params['top_p'] = float(event.value) if event.value else None
                except ValueError:
                    pass
            self.tui_state.set_generation_params(role_name, params)


class ChunkerPanel(Vertical):
    """
    Panel for manually reviewing, editing, and approving text chunks.
    """
    def compose(self) -> ComposeResult:
        yield Static("## Manual Chunker", classes="panel-title")

        source_file_path = "input_data/marcus_source_material.md"
        try:
            with open(source_file_path, "r", encoding="utf-8") as f:
                self.source_text = f.read()
        except FileNotFoundError:
            yield Static(f"Error: Source file not found at {source_file_path}")
            return

        self.file_sha256 = hashlib.sha256(self.source_text.encode('utf-8')).hexdigest()
        self.artifact_store = ArtifactStore(base_path='artifacts')
        self._load_chunks_from_db()

        with Horizontal(id="chunk_creation_controls"):
            yield Static("Questions for New Chunks:", classes="label")
            self.min_questions_input = Input(value="8", id="min_questions_input")
            yield self.min_questions_input
        
        with VerticalScroll():
            self.text_area = TextArea(self.source_text, id="chunk_text_area", language="markdown")
            yield self.text_area
            self.chunks_table = DataTable(id="chunks_list_table", classes="chunks-table")
            self.chunks_table.add_columns("ID", "Start", "End", "Word Count", "Min Q's", "Content Preview")
            yield self.chunks_table
        
        self.word_count_static = Static("Selected Words: 0", id="selected_word_count")
        yield self.word_count_static
        yield Static("", id="generated_chunks_display")

        with Horizontal(id="chunker-buttons"):
            yield Button("Auto-Chunk Source", id="auto_chunk_button")
            yield Button("Create Manual Chunk", id="create_manual_chunk_button")
            yield Button("Merge Chunks", id="merge_chunks_button")
            yield Button("Split Chunk", id="split_chunk_button")
            yield Button("Delete Selected", id="delete_chunk_button")
            yield Button("Approve & Send", id="approve_chunk_set_button")
            yield Button("Save Source Text", id="save_source_text_button")

    def _load_chunks_from_db(self):
        """Loads chunks from the database for the current source file."""
        conn = get_db_connection()
        self.current_chunks = []
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT file_id FROM files WHERE sha256 = ?", (self.file_sha256,))
            file_row = cursor.fetchone()
            if file_row:
                file_id = file_row['file_id']
                cursor.execute("SELECT * FROM chunks WHERE file_id = ? ORDER BY start_offset", (file_id,))
                db_chunks = cursor.fetchall()
                if db_chunks:
                    for row in db_chunks:
                        chunk_content = self.artifact_store.get(row['text_sha256']).decode('utf-8')
                        in_memory_id = hashlib.sha256(f"{self.file_sha256}-{row['start_offset']}-{row['end_offset']}".encode('utf-8')).hexdigest()
                        self.current_chunks.append({
                            "chunk_id": in_memory_id,
                            "content": chunk_content,
                            "start_offset": row['start_offset'],
                            "end_offset": row['end_offset'],
                            "lang": row['lang'],
                            "anchors": json.loads(row['anchors']),
                            "min_questions": row['min_questions'],
                            "status": row['status']
                        })
        except Exception as e:
            logging.error(f"Error loading chunks from DB: {e}")
        finally:
            conn.close()


    def on_mount(self) -> None:
        self.refresh_chunks_table()
        self.set_interval(0.2, self.check_selection_change)
        self._last_selection_details = None

    def check_selection_change(self) -> None:
        if self.text_area.has_focus and self.text_area.selection:
            self.update_word_count()

    def update_word_count(self) -> None:
        try:
            selected_text = self.text_area.selected_text
            word_count = len(selected_text.split()) if selected_text else 0
            self.word_count_static.update(f"Selected Words: {word_count}")

            if selected_text:
                start_offset = get_char_index_from_row_col(self.text_area.text, *self.text_area.selection.start)
                end_offset = get_char_index_from_row_col(self.text_area.text, *self.text_area.selection.end)
                self._last_selection_details = {"text": selected_text, "start": start_offset, "end": end_offset}
            else:
                self._last_selection_details = None
        except Exception as e:
            logging.error(f"Error updating word count: {e}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id
        min_questions = 8
        try:
            min_questions = int(self.min_questions_input.value)
        except (ValueError, TypeError):
            self.query_one("#generated_chunks_display").update("Invalid 'Number of Questions'. Using default 8.")

        if button_id == "auto_chunk_button":
            self.current_chunks = chunk_text(self.source_text, self.file_sha256, min_questions=min_questions)
            self.query_one("#generated_chunks_display").update(f"Generated {len(self.current_chunks)} chunks automatically.")
            self.refresh_chunks_table()
        elif button_id == "delete_chunk_button":
            self._delete_selected_chunk()
        elif button_id == "create_manual_chunk_button":
            self._create_manual_chunk_from_selection(min_questions)
        elif button_id == "merge_chunks_button":
            self._merge_chunks_in_selection(min_questions)
        elif button_id == "split_chunk_button":
            self._split_chunk_at_selection(min_questions)
        elif button_id == "approve_chunk_set_button":
            self._send_chunks_to_pipeline(self.current_chunks)
        elif button_id == "save_source_text_button":
            self._save_source_text()

    def _save_source_text(self):
        try:
            source_file_path = "input_data/marcus_source_material.md"
            with open(source_file_path, "w", encoding="utf-8") as f:
                f.write(self.text_area.text)
            self.query_one("#generated_chunks_display").update("Source text saved successfully! You may want to re-ingest and re-chunk.")
            self.source_text = self.text_area.text
            self.file_sha256 = hashlib.sha256(self.source_text.encode('utf-8')).hexdigest()
        except Exception as e:
            self.query_one("#generated_chunks_display").update(f"Error saving source text: {e}")

    def _delete_selected_chunk(self):
        selected_row_index = self.chunks_table.cursor_row
        if selected_row_index is not None and selected_row_index < len(self.current_chunks):
            chunk_to_delete = self.current_chunks.pop(selected_row_index)
            # Database deletion logic...
            self.refresh_chunks_table()
        else:
            self.query_one("#generated_chunks_display").update("No chunk selected to delete.")

    def _create_manual_chunk_from_selection(self, min_questions: int):
        if self._last_selection_details:
            details = self._last_selection_details
            manual_chunk = create_manual_chunk(
                full_text=self.source_text, file_sha256=self.file_sha256,
                start_offset=details['start'], end_offset=details['end'],
                min_questions=min_questions
            )
            manual_chunk['status'] = 'draft'
            self.current_chunks.append(manual_chunk)
            self.current_chunks.sort(key=lambda x: x['start_offset'])
            self.refresh_chunks_table()

            # Save the new chunk to the database
            conn = get_db_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT file_id FROM files WHERE sha256 = ?", (self.file_sha256,))
                file_row = cursor.fetchone()
                if file_row:
                    file_id = file_row['file_id']
                    chunk_hash = hashlib.sha256(manual_chunk['content'].encode('utf-8')).hexdigest()
                    self.artifact_store.put(manual_chunk['content'].encode('utf-8'))
                    cursor.execute("INSERT INTO chunks (file_id, title, start_offset, end_offset, text_sha256, lang, anchors, status, min_questions) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                   (file_id, f"Chunk {manual_chunk['chunk_id'][:8]}", manual_chunk['start_offset'], manual_chunk['end_offset'], chunk_hash, manual_chunk['lang'], json.dumps(manual_chunk['anchors']), "draft", manual_chunk['min_questions']))
                    conn.commit()
            except Exception as e:
                logging.error(f"Error saving manual chunk to DB: {e}")
            finally:
                conn.close()
        else:
            self.query_one("#generated_chunks_display").update("No text selected to create a manual chunk.")

    def _merge_chunks_in_selection(self, min_questions: int):
        if not self._last_selection_details:
            return
        sel_start, sel_end = self._last_selection_details['start'], self._last_selection_details['end']
        chunks_to_merge = [c for c in self.current_chunks if not (c['end_offset'] <= sel_start or c['start_offset'] >= sel_end)]
        if len(chunks_to_merge) < 2:
            return

        new_start = min(c['start_offset'] for c in chunks_to_merge)
        new_end = max(c['end_offset'] for c in chunks_to_merge)
        merged_chunk = create_manual_chunk(self.source_text, self.file_sha256, new_start, new_end, min_questions=min_questions)
        self.current_chunks = [c for c in self.current_chunks if c not in chunks_to_merge]
        self.current_chunks.append(merged_chunk)
        self.current_chunks.sort(key=lambda x: x['start_offset'])
        self.refresh_chunks_table()

    def _split_chunk_at_selection(self, min_questions: int):
        if not self._last_selection_details:
            return
        split_point = self._last_selection_details['start']
        chunk_to_split = None
        for chunk in self.current_chunks:
            if chunk['start_offset'] < split_point < chunk['end_offset']:
                chunk_to_split = chunk
                break
        if not chunk_to_split:
            return

        part1 = create_manual_chunk(self.source_text, self.file_sha256, chunk_to_split['start_offset'], split_point, min_questions=min_questions)
        part2 = create_manual_chunk(self.source_text, self.file_sha256, split_point, chunk_to_split['end_offset'], min_questions=min_questions)
        self.current_chunks = [c for c in self.current_chunks if c != chunk_to_split]
        self.current_chunks.extend([part1, part2])
        self.current_chunks.sort(key=lambda x: x['start_offset'])
        self.refresh_chunks_table()

    def _send_chunks_to_pipeline(self, chunks_to_send: list):
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT file_id FROM files WHERE sha256 = ?", (self.file_sha256,))
            file_row = cursor.fetchone()
            if not file_row:
                return
            file_id = file_row['file_id']
            cursor.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))
            for chunk in chunks_to_send:
                chunk_hash = hashlib.sha256(chunk['content'].encode('utf-8')).hexdigest()
                self.artifact_store.put(chunk['content'].encode('utf-8'))
                cursor.execute("INSERT INTO chunks (file_id, title, start_offset, end_offset, text_sha256, lang, anchors, status, min_questions) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (file_id, f"Chunk {chunk['chunk_id'][:8]}", chunk['start_offset'], chunk['end_offset'], chunk_hash, chunk['lang'], json.dumps(chunk['anchors']), "pending", chunk['min_questions']))
            conn.commit()
            self.query_one("#generated_chunks_display").update(f"{len(chunks_to_send)} chunks approved and saved.")
        finally:
            conn.close()

    def refresh_chunks_table(self) -> None:
        self.chunks_table.clear()
        for chunk in self.current_chunks:
            word_count = len(chunk['content'].split())
            self.chunks_table.add_row(chunk['chunk_id'][:8], chunk['start_offset'], chunk['end_offset'], word_count, chunk.get('min_questions', 8), chunk['content'][:100].replace('\n', ' '))


class ReviewQueuePanel(VerticalScroll):
    """
    Panel for the final human review and approval/rejection of generated samples.
    """
    selected_sample_id = reactive(None)

    def compose(self):
        yield Static("## Review Queue", classes="panel-title")
        self.data_table = DataTable(id="review_samples_table")
        self.data_table.add_columns("ID", "Role", "Question", "Answer Excerpt", "Tier")
        yield self.data_table

        with VerticalScroll(id="review_details_panel"):
            yield Static("Chunk Excerpt:", id="chunk_excerpt_label")
            yield Static("", id="chunk_excerpt_display")
            yield Static("Question:", id="review_question_label")
            yield Static("", id="review_question_display")
            yield Static("Answer:", id="review_answer_label")
            yield Static("", id="review_answer_display")
            yield Static("Critic Notes:", id="critic_notes_label")
            yield Static("", id="critic_notes_display")
            yield Static("Sample ID: N/A | Tier: N/A", id="running_tally")

    def on_mount(self) -> None:
        self.refresh_samples()

    def refresh_samples(self) -> None:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT sample_id, chunk_id, role, payload_json, tier FROM samples WHERE approved = 0 ORDER BY sample_id ASC")
            self.samples = [dict(row) for row in cursor.fetchall()]

            self.data_table.clear()
            rows = []
            for sample in self.samples:
                payload = json.loads(sample['payload_json'])
                question = payload.get("q", "N/A")
                answer = payload.get("a", "")
                rows.append((sample['sample_id'], sample['role'], question, answer[:100] + "...", sample['tier']))
            
            self.data_table.add_rows(rows)
            if self.samples:
                self.data_table.cursor_row = 0
                self.select_row(0)
            else:
                self._clear_sample_details()
        except Exception as e:
            logging.error(f"Error refreshing review samples: {e}")
        finally:
            conn.close()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self.select_row(event.cursor_row)

    def select_row(self, row_index: int):
        if 0 <= row_index < len(self.samples):
            sample = self.samples[row_index]
            self.selected_sample_id = sample['sample_id']
            self._display_sample_details(sample)
        else:
            self.selected_sample_id = None
            self._clear_sample_details()

    def _display_sample_details(self, sample: dict):
        payload = json.loads(sample["payload_json"])
        
        conn = get_db_connection()
        chunk_excerpt = "N/A"
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT text_sha256 FROM chunks WHERE chunk_id = ?", (sample['chunk_id'],))
            chunk_data = cursor.fetchone()
            if chunk_data:
                artifact_store = ArtifactStore(base_path='artifacts')
                full_chunk_text = artifact_store.get(chunk_data['text_sha256']).decode('utf-8')
                chunk_excerpt = full_chunk_text[:500] + "..."
        finally:
            conn.close()

        question = payload.get("q", "N/A")
        answer = payload.get("a", "N/A")
        critic_notes = str(payload.get("fix", "N/A"))

        self.query_one("#chunk_excerpt_display").update(chunk_excerpt)
        self.query_one("#review_question_display").update(question)
        self.query_one("#review_answer_display").update(answer)
        self.query_one("#critic_notes_display").update(critic_notes)
        self.query_one("#running_tally").update(f"Sample ID: {sample['sample_id']} | Tier: {sample['tier']}")

    def _clear_sample_details(self):
        for id in ["#chunk_excerpt_display", "#review_question_display", "#review_answer_display", "#critic_notes_display"]:
            self.query_one(id).update("")
        self.query_one("#running_tally").update("Sample ID: N/A | Tier: N/A")


class LogsPanel(VerticalScroll):
    """
    Panel for displaying application logs and running CLI commands.
    """
    def compose(self):
        yield Static("## Logs & Commands", classes="panel-title")
        
        with Horizontal(id="command_buttons"):
            yield Button("Ingest", id="run_ingest_button")
            yield Button("Chunk", id="run_chunk_button")
            yield Button("Run All", id="run_all_button")
            yield Button("Export", id="run_export_button")
            yield Button("Audit", id="run_audit_button")
            yield Button("Verify", id="run_verify_button")

        self.log_display = RichLog(highlight=True, wrap=True, id="log_display")
        yield self.log_display
