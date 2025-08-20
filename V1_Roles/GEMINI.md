## Core Mandates (Self-Correction)
- If the code debug says something is wrong you cannot assume that everything is to blame except you. The first thing to do is to check the documentation. Debugs do not lie. You cannot blame always something else.

## Project Progress Update (as of August 14, 2025)

This document outlines the current status of the `marcus-dataset-builder` project, detailing completed tasks and remaining work based on the `marcus_spec.md`.

### Overall Status: Significant Progress - Unblocked

The core pipeline components are largely implemented and integrated. The TUI has a foundational structure with several panels functional, but requires further development for full interactivity and data display.

### Completed Tasks (Phase 1: Core Pipeline Implementation & Refinement)

**1. Ingestion (`ingest/`)**
*   **`loader.py`**: Reviewed. Correctly loads `.txt` and `.md` files, integrates normalization and language detection. PDF support is optional and not yet implemented.
*   **`normalize.py`**: Reviewed. Implements Unicode normalization, smart quote replacement, whitespace normalization, and Markdown heading extraction.
*   **`langdetect.py`**: Reviewed. Uses `langdetect` library with a fallback to English.

**2. Chunking (`chunker/`)**
*   **`chunker.py`**: Refactored `chunk_text` to use direct character offsets for `start_offset` and `end_offset`, improving robustness and efficiency. Implements configurable word counts, overlap, Markdown boundaries, sentence splitting, and deterministic IDs.
*   **`heuristics.py`**: Reviewed. Correctly splits by Markdown headings and detects anchors.

**3. Providers (`providers/`)**
*   **`base.py`**: Implemented `BaseProvider` abstract class with `generate_json` interface and `SchemaError`. Integrated `tenacity` for robust retries with exponential backoff and jitter, excluding `SchemaError` from retries.
*   **Concrete Providers (`gemini.py`, `anthropic.py`, `openai.py`, `deepseek.py`, `grok.py`)**:
    *   Modified to return generated JSON, latency, tokens in, and tokens out.
    *   Removed redundant `rpm` parameter and `asyncio.sleep` from `__init__` and `generate_json` methods, centralizing rate-limiting in the `Router`.

**4. Roles (`roles/`)**
*   **All Role Files (`questioner.py`, `writer.py`, `critic.py`, `rewriter.py`, `redteam.py`)**: Reviewed. All specified `PROMPT` constants are correctly hardcoded.

**5. Orchestration (`orchestrator/`)**
*   **`runner.py`**:
    *   Removed duplicate retry logic, relying solely on `tenacity` in `BaseProvider`.
    *   Populates `latency_ms`, `tokens_in`, `tokens_out` from provider responses.
    *   Refined error handling to specifically catch `SchemaError` and general `Exception`.
    *   Job leasing mechanism is in place.
    *   Ensured `metrics_tracker.close()` is called on shutdown.
*   **`router.py`**:
    *   Provider objects are instantiated once in `__init__` and reused.
    *   Rate-limiting (token bucket-like) and `Retry-After` header handling are centralized.
    *   Semaphore release logic corrected to ensure single release per request.
    *   Circuit breaking is implemented.
*   **`metrics.py`**: Reviewed. Records metrics and properly closes its database connection.

**6. Quality Control (`qc/`)**
*   **`schemas.py`**: Reviewed. Pydantic models are well-defined and closely mirror `responseSchema`.
*   **`validate.py`**:
    *   `is_obvious` enhanced with lexical overlap checks and integrated with `chunk_text`.
    *   Content-based validation for `WriterOutput` (checking `source_offsets` validity) implemented.
    *   Content-based validation for `CriticOutput` (consistency of judgment) implemented.
    *   Red-Team scoring logic implemented (consistency of `passed` and `corrected_refusal`).
*   **`dedup.py`**: Reviewed. Implements MinHash LSH for approximate deduplication as specified.

**7. Storage & Idempotency (`store/`)**
*   **`db.py`**: Reviewed. `payload_hash` column added to `samples` table.
*   **`artifacts.py`**: Implemented with atomic writes including `f.flush()` and `os.fsync()` for stronger durability.
*   **Leases & Audit**: Handled in `orchestrator/runner.py` and `cli/main.py` (reviewed).

**8. Export (`export/`)**
*   **`merge.py`**: Implemented tiered merge, filtering for `gold` tier samples.
*   **`manifest.py`**: Gets `dataset_version` from `config.yaml` and calculates/includes `hash_of_inputs`.

### Overall Status: Unit Testing & Provider Mocking Resolved

The project has successfully resolved the blocking issues related to comprehensive unit tests within the `providers/` module. The challenges encountered with `tenacity` for retry logic and the mocking of asynchronous external API clients have been addressed.

**Key Resolutions:**

1.  **`tenacity` Retry Logic:** The `BaseProvider`'s `generate_json` method now correctly uses `retry_if_not_exception_type(SchemaError)`, ensuring that `SchemaError` exceptions do not trigger retries. The `test_schema_error_no_retry` test now passes as expected.
2.  **Provider-Specific Mocking:** Unit tests for all concrete providers (`Gemini`, `Anthropic`, `DeepSeek`, `Grok`, `OpenAI`) have been refined to accurately mock asynchronous API client calls and their nested response structures. All provider-specific tests, including those for schema errors, are now passing.
3.  **Enhanced JSON Parsing:** A robust `_parse_json_response` method has been added to `BaseProvider` to handle common formatting issues (e.g., markdown code blocks) and centralize `json.JSONDecodeError` handling, raising `SchemaError` for invalid JSON.
4.  **Standardized Provider Initialization:** All concrete providers now correctly pass `base_url` to `super().__init__` and their respective API client initializations, improving flexibility and consistency.

This resolution unblocks further development and allows the project to proceed to the next phases.

### Remaining Tasks (Phase 2: TUI Implementation & Integration)

**1. TUI Core & Panel Functionality**
*   **`tui/app.py`**:
    *   `action_approve` and `action_reject` are integrated with `ReviewQueuePanel`'s selected sample.
    *   `action_edit` is implemented using `EditSampleModal`.
    *   `on_button_pressed` correctly passes `base_url_override` to `pipeline_doctor`.
*   **`tui/panels.py`**:
    *   `DashboardPanel` watches and displays `tui_state.chunk_status` and `tui_state.throughput`.
    *   `ProvidersPanel` loads initial API key/model values from config.
    *   `RolesPanel` loads initial role configurations from config.
    *   `ChunkerPanel`: "Approve Chunk Set" button is functional (calls `_send_chunks_to_pipeline`).
    *   `ReviewQueuePanel` refactored to use `DataTable` for multiple samples, exposes `selected_sample_id`, and has `refresh_samples`.
*   **`tui/modals.py`**: `EditSampleModal` created for editing sample JSON.

**2. Remaining TUI Panel Functionality (Detailed Breakdown)**
*   **`ChunkerPanel`**:
    *   **Implement "Merge Chunks" and "Split Chunk" buttons**: These are currently marked as "(Not Implemented)". This would involve complex logic for manipulating chunks in the `TextArea` and updating the `auto_chunks` list, potentially requiring re-chunking or more granular chunk manipulation from the `chunker` module. (Lower priority for initial functional prototype).
*   **`tui/widgets.py`**:
    *   **Implement any custom widgets needed**: Review existing widgets and determine if any further custom widgets are required for a polished UI.
*   **`tui/state.py`**:
    *   **Ensure `TUIState` holds all necessary data and provides methods for updating it**: While core updates are handled, review if any other UI elements require specific state management that is not yet covered.

**3. Ensure TUI Reactivity**
*   **Use Textual's features to make panels and widgets react to changes in `TUIState`**: While some reactivity is in place (e.g., `DashboardPanel`), a comprehensive review is needed to ensure all UI elements dynamically update based on `TUIState` changes. This might involve adding more `watch` decorators or ensuring proper `refresh` calls.

### Phase 3: Testing & Refinement (To be started after Phase 2)

1.  **Unit Tests**: Write comprehensive unit tests for all modules.
2.  **Acceptance Tests**: Implement and run the specified acceptance tests.
3.  **Error Handling & Logging**: Comprehensive review for robustness.
4.  **Documentation**: Update `README.md`.