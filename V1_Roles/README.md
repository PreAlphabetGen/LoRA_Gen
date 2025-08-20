# LoRA_Gen

**Mission:** Transform the Marcus corpus into a high-yield LoRA dataset by: deterministic chunking → multi-provider role pipeline (Questioner, Writer, Critic, Rewriter, Red-Team) → strict JSON/QC → human approval → dedup/export. Include a fast text-based UI (TUI) to monitor progress, enter API keys, map roles→providers, tune generation params, run a manual Chunker, and approve examples. Idempotent, resume-safe, rate-limit aware.

---

## Quick Start

```
pip install -e .
export GEMINI_API_KEY=... ANTHROPIC_API_KEY=... OPENAI_API_KEY=... DEEPSEEK_API_KEY=... GROK_API_KEY=...
python -m cli.main pipeline doctor
python -m cli.main pipeline ingest --path input/
python -m cli.main pipeline chunk
python -m cli.main pipeline run
python -m cli.main pipeline export
```
