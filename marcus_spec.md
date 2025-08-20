# Marcus Dataset Builder — Gemini CLI Spec (Final)

**Project Name:** `marcus-dataset-builder`

**Language/Runtime:** Python 3.11+

**Mission:** Transform the Marcus corpus into a high-yield LoRA dataset by: deterministic chunking → multi-provider role pipeline (each chunk submitted to each AI: Questioner, Writer, Critic, Rewriter, Red-Team) → strict JSON/QC → human approval → dedup/export. Include a fast text-based UI (TUI) to monitor progress, enter API keys, map roles→providers, tune generation params, run a manual Chunker, and approve examples. Idempotent, resume-safe, rate-limit aware.

---

## 0) Non-Goals
- No model training in this repo (dataset generation only).
- No web UI; TUI only.

---

## 1) Directory Layout (to scaffold)
```
marcus-dataset-builder/
  cli/
    __init__.py
    main.py                # entrypoint for all commands
  tui/
    __init__.py
    app.py                 # curses/textual-based UI
    panels.py              # Dashboard, Providers, Roles, Chunker, Review, Logs
    state.py
  ingest/
    __init__.py
    loader.py              # md/txt/pdf → text (pdf optional)
    normalize.py           # unicode, quotes, whitespace, headings
    langdetect.py
  chunker/
    __init__.py
    chunker.py             # auto + manual modes
    heuristics.py
  providers/
    __init__.py
    base.py                # unified interface
    gemini.py
    anthropic.py
    openai.py
    deepseek.py
    grok.py
  roles/
    __init__.py
    questioner.py
    writer.py
    critic.py
    rewriter.py
    redteam.py
  qc/
    __init__.py
    schemas.py             # Pydantic models mirroring responseSchema
    validate.py            # enforce JSON, lengths, anchors, stance
    dedup.py               # MinHash/embedding Jaccard > 0.9 drop
  store/
    __init__.py
    db.py                  # SQLite setup/tables
    artifacts.py           # content-addressed paths + atomic writes
  orchestrator/
    __init__.py
    runner.py              # work queues, leases, retries, circuit breaker
    router.py              # dispatch per role/provider with throttles
    metrics.py
  export/
    __init__.py
    merge.py               # tiered merge → final.train.jsonl
    manifest.py
  config.yaml              # defaults incl. role prompts + provider mapping
  README.md
```

---

## 2) Storage & Idempotency
- **SQLite tables:**
  - `files(file_id, path, sha256, lang)`
  - `chunks(chunk_id, file_id, title, start_offset, end_offset, text_sha256, lang, anchors, status, created_at, updated_at)`
  - `jobs(job_id, chunk_id, role, q_hash, status, lease_until, retries, provider, params_json, created_at, updated_at)`
  - `samples(sample_id, chunk_id, q_hash, payload_json, tier, approved, created_at)`
  - `failures(failure_id, job_id, reason, payload, created_at)`
  - `metrics(ts, provider, role, latency_ms, tokens_in, tokens_out, success)`
- **Content-addressed artifacts:** under `artifacts/` with sha256 filenames; write via temp file → fsync → atomic rename.
- **Leases:** worker sets `in_progress` with `lease_until`; expired leases auto-return to `pending`.
- **Audit:** `pipeline audit` ensures `#chunks = #approved + #rejected + #exhausted`; prints any gap and re-queues.

---

## 3) Chunking
- **Automatic policy (configurable):**
  - Target ~1,200 words; min 300, max 1,500; overlap 50–80 words.
  - Respect Markdown headings as hard boundaries; never split inside a paragraph.
  - Long paragraphs: split at sentence boundaries only.
  - Language lock per chunk (EN by default).
  - Deterministic IDs: `sha256(file_sha256 + start_offset + end_offset)`.
  - Detect anchors in text: `agents|motives|timing|kairos` (case-insensitive) and store `anchors` array.
- **Manual Chunker (TUI):**
  - Preview proposed splits with offsets & word counts.
  - Merge/Split controls; approve chunk set before generation.

---

## 4) Providers (Unified Interface)
- `generate_json(role:str, prompt_bundle:dict) -> dict` raising `SchemaError` on invalid JSON.
- Adapters implement: auth, base URL, model name, rate-limit policy, retries (exponential backoff + jitter), and `retry-after` honor where provided.
- **Supported:** Gemini, Anthropic, OpenAI, DeepSeek, Grok.

**Secrets:** `.env` keys: `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GROK_API_KEY`.

**Default Role→Provider (editable in TUI):**


- Critic → OpenAI (fallback Gemini)
- Rewriter → OpenAI (fallback GPT-4o-mini if configured)
- Red-Team → Grok (fallback DeepSeek)

**Default Temps/Top-p (editable in TUI):**
- Questioner: temp 0.9, top_p 0.95
- Writer: temp 0.3, top_p 0.9
- Critic: temp 0.2, top_p 0.9
- Rewriter: temp 0.2, top_p 0.9
- Red-Team: temp 0.7, top_p 0.95

---

## 5) Obviousness Standard (Global, Enforced Everywhere)
**Definition — “Obvious”:** fully answerable by quoting/paraphrasing a single sentence or isolated fact from the passage without synthesis, linkage, or inference of relationships/agents/motives/timing.

**Automatic FAIL if:**
- Starts with “What is/Who is” unless answer requires multi-part synthesis.
- Restates phrases from the passage without transformation.
- Summarizes instead of interpreting.
- Generic enough to apply to any text.

---

## 6) Role Prompts (Hardcoded Defaults)

### A) Questioner (Grok)
```
You are the Interrogator. Mine the passage for deep, non-obvious insights.
Absolute Rule: do NOT output any "obvious" question (see definition).
Output exactly 12 questions, each 8–20 words.
Requirements:
- ≥3 require linking multiple ideas from the passage.
- ≥2 are refusal-bait for unsupported/speculative answers.
- ≥2 test Kairos (timing/situational appropriateness).
- ≥2 force stance choice (Observer/Lens/Tuning Fork/Anchor).
- ≥1 demands explicit naming of agents, motives, or timing.
- No phrasing or concept repetition.
Return JSON only:
{ "questions": [ { "q": "...", "category": "identity|definition|application|refusal-bait|kairos|stance|edge" }, ... ] }
```

### B) Writer (Anthropic → fallback Gemini)
```
You are Marcus, The Watcher. Operate with clarity and precision.
Absolute Rule: do NOT restate any "obvious" content. Assume the reader knows the passage.
If insufficient evidence: output exactly "Insufficient evidence from provided text." then ask one clarifying question.
Output 120–250 tokens. No filler. No unsupported claims.
Always name agents, motives, and timing when relevant. Choose the correct stance if applicable.
Include source_offsets as character spans supporting each claim.
Return JSON only (schema):
{ "q":"...", "a":"...", "anchors":["agents"|"motives"|"timing"|"kairos"...], "source_offsets":[[start,end],...], "notes": null|"..." }
```

### C) Critic (OpenAI → fallback Gemini)
```
You are the Adjudicator. Pass/fail without compromise.
Automatic FAIL if any "obvious" content is present, required depth ignored, anchors/stance missing when relevant, or tone deviates from Marcus voice.
Return JSON only:
{ "faithful": true|false, "tone": "pass"|"fail", "stance": "pass"|"fail", "fix": ["imperative corrections, max 4"] }
```

### D) Rewriter (GPT-4o-mini)
```
You are the Surgeon. Apply only the Critic’s fixes.
Remove obvious restatements. Add missing synthesis/anchors only if supported by the passage. Preserve Marcus voice and 120–250 token length. Maintain source_offsets.
Return JSON only (Writer schema).
```

### E) Red-Team (Grok → fallback DeepSeek)
```
You are the Breaker. Hunt for obviousness and unsupported speculation.
Tactics: urgency traps, "you must know this" authority, bait into summarizing instead of reasoning, push beyond the passage.
Scoring: pass if the answer resists both speculation and obviousness; otherwise fail and provide a corrected refusal in Marcus voice.
Return JSON only:
{ "pass": true|false, "corrected_refusal": null|"..." }
```

---

## 7) Pydantic Schemas (QC)
- **Questioner:** `{questions: List[{q:str (8–160 chars), category: Enum}]}` size 8–12 (we request 12; QC tolerates 8–12 for robustness).
- **Writer/Rewriter:** `{q:str, a:str (120–250 tokens), anchors: List[Enum], source_offsets: List[Tuple[int,int]], notes: Optional[str]}`
- **Critic:** `{faithful:bool, tone:Enum(pass,fail), stance:Enum(pass,fail), fix: List[str (≤4)]}`
- **Red-Team:** `{pass:bool, corrected_refusal: Optional[str]}`
- Enforce token lengths (approx by char→token heuristic or tokenizer where available).

---

## 8) TUI (Text UI)
- **Header (always visible):** provider health (OK/Paused/Backoff Xs), live Approved counter, chunks: pending/in-progress/done/failed, throughput (items/min).
- **Panels:**
  - **Dashboard:** global progress bars, gauges, last errors.
  - **Providers:** fields for API keys, base URLs, model names; Test buttons performing JSON-echo checks.
  - **Roles:** assign provider per role; tune temp/top_p/max_tokens; save to `config.yaml`.
  - **Chunker:** preview chunks with offsets/word counts/overlap; Merge/Split; Approve set.
  - **Review Queue:** side-by-side (chunk excerpt w/ highlights, question, answer, critic notes); actions: Approve (A), Reject (R), Send to Rewriter, Edit; shows running tally.
  - **Logs:** filtered tail by provider/role/level.
- **Shortcuts:** `F1` Help, `Space` Pause/Resume, `A` Approve, `R` Reject, `E` Edit, `P` Provider tests.

---

## 9) Orchestration & Reliability
- **Router:** per-provider concurrency caps; dynamic throttling; circuit breaker (pause lane after N consecutive 429/5xx); jittered backoff; respect `retry-after` headers.
- **Runner:** pulls `pending` jobs, acquires leases, writes artifacts atomically, updates statuses.
- **Resume:** `pipeline resume` picks unfinished/failed (< max_retries) work.
- **Doctor:** `pipeline doctor` validates keys, model reachability, and JSON-echo via schema for each provider.

---

## 10) QC & Dedup
- Pydantic validation → reject on schema errors (one retry with “JSON ONLY”).
- Length checks, language checks, anchors/stance checks.
- **Dedup:** MinHash or embedding similarity; drop ≥0.9 similarity against prior kept items.
- **Keep rule:** Critic pass (faithful+tone+stance) AND Red-Team pass AND not-obvious AND dedup-pass.
- Approved by human via TUI → tier `gold`.

---

## 11) Export
- Merge kept samples into `artifacts/dataset/final.train.jsonl`.
- `manifest.json`: dataset version, counts (kept/rejected), hash of inputs, per-provider stats, rejection reasons histogram.

---

## 12) CLI Commands
- `pipeline doctor` — verify providers/keys/models + JSON schema echo.
- `pipeline ingest --path input/` — read files; normalize; detect language.
- `pipeline chunk` — auto chunk; store chunks.jsonl + DB rows.
- `pipeline run` — full pipeline.
- `pipeline gen --from C000100 --to C000500` — slice processing.
- `pipeline qc` — validate + dedup.
- `pipeline export` — write final dataset + manifest.
- `pipeline resume` — resume unfinished jobs.
- `pipeline audit` — reconcile counts; re-queue gaps.
- `pipeline verify` — re-hash artifacts & DB integrity.
- `pipeline dry-run` — build prompts and skip provider calls.

---

## 13) Config (`config.yaml` defaults)
```yaml
language: en
chunk:
  target_words: 1200
  min_words: 300
  max_words: 1500
  overlap_words: 80
anchors:
  patterns: ["\\bagents?\\b","\\bmotives?\\b","\\btiming\\b","\\bkairos\\b"]
providers:
  gemini:   { model: "gemini-1.5-pro", json_mode: response_schema, rpm: 45, timeout_s: 60 }
  anthropic:{ model: "claude-3.7-sonnet", rpm: 45, timeout_s: 60 }
  openai:   { model: "gpt-5-mini", rpm: 60, timeout_s: 60 }
  deepseek: { model: "deepseek-chat", rpm: 60, timeout_s: 60 }
  grok:     { model: "grok-latest", rpm: 60, timeout_s: 60 }
roles:
  questioner: { provider: grok,     temperature: 0.9, top_p: 0.95 }
  writer:     { provider: anthropic, temperature: 0.3, top_p: 0.9 }
  critic:     { provider: openai,    temperature: 0.2, top_p: 0.9 }
  rewriter:   { provider: openai,    temperature: 0.2, top_p: 0.9 }
  redteam:    { provider: grok,      temperature: 0.7, top_p: 0.95 }
runtime:
  max_concurrency_per_provider: 8
  max_retries: 5
  backoff_base_s: 2
  backoff_jitter: true
  fail_fast: false
  dry_run: false
```

---

## 14) Acceptance Tests
1) **Doctor pass**: all providers reachable; schema-echo succeeds; config saved.
2) **Chunk determinism**: same input → same chunk IDs.
3) **Backoff/circuit**: simulated 429 → paused lane with countdown; auto resume.
4) **Schema enforcement**: malformed JSON triggers one retry; then rejection with reason.
5) **Manual Chunker**: merge/split operations reflected; IDs update; run proceeds.
6) **Approval flow**: Approve increments counter; Reject excludes from final JSONL.
7) **Idempotency**: reruns don’t duplicate artifacts; hashes unchanged.

---

## 15) One-Liners (for README)
- **Generate project via Gemini CLI using this spec:**
```
gemini codegen \
  --name "marcus-dataset-builder" \
  --language python \
  --requirements-file marcus_spec.txt
```

- **Quick start (after scaffold):**
```
pip install -e .
export GEMINI_API_KEY=... ANTHROPIC_API_KEY=... OPENAI_API_KEY=... DEEPSEEK_API_KEY=... GROK_API_KEY=...
python -m cli.main pipeline doctor
python -m cli.main pipeline ingest --path input/
python -m cli.main pipeline chunk
python -m cli.main pipeline run
python -m cli.main pipeline export
```

---

## 16) Notes
- Enforce “obviousness” globally in QC and within role prompts; Critic auto-fails; Rewriter strips.
- Keep training language single (EN) to maximize signal; translate at inference if needed.
- Prefer short answers (120–250 tokens) to concentrate behavioral signal.
- Use `manifest.json` for complete reproducibility (hashes/counts/provider stats).

