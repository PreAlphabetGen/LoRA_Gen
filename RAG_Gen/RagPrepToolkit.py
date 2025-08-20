#!/usr/bin/env python3
"""
Marcus RAG Prep Toolkit

One-file, batteries-included script to turn a folder of Markdown files
into a JSONL index ready for Retrieval-Augmented Generation (RAG).

Features
- Walk a folder of .md/.txt files
- Parse Markdown headings (# .. ######) to preserve document structure
- Chunk semantically by heading-aware paragraphs to ~800–1000 tokens
  with ~180-token overlap (configurable)
- Auto-tag chunks (cards, suits, numbers, decks, key topics)
- Record offsets, breadcrumb path, language, tags
- Write JSONL index (one chunk per line)
- Optional: create embeddings (sentence-transformers) and save to .parquet

Usage
  python rag_prep.py \
      --source ./sources \
      --out-jsonl ./out/rag_index.jsonl \
      --chunk-size 1000 --chunk-overlap 180 \
      --langs en es \
      --make-embeddings \
      --embedding-model mixedbread-ai/mxbai-embed-large-v1

Notes
- If tiktoken is installed, token counts use your base model's tokenizer
  (--tokenizer gpt2|cl100k_base|deepseek). Otherwise it falls back to a
  simple word estimate (~1 token ≈ 0.75 words).
- Language autodetection uses langdetect if available; you can also pass
  --default-lang.

Requirements (install as needed)
  pip install regex tqdm langdetect orjson pandas pyarrow sentence-transformers tiktoken

"""

from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

try:
    import orjson  # faster json dumps
    def dumps(obj):
        return orjson.dumps(obj)
except Exception:
    def dumps(obj):
        return json.dumps(obj).encode("utf-8")

try:
    from langdetect import detect  # type: ignore
except Exception:
    detect = None  # fallback used

try:
    import tiktoken  # type: ignore
except Exception:
    tiktoken = None

try:
    from tqdm import tqdm  # type: ignore
except Exception:
    def tqdm(x, **kwargs):
        return x

# ------------------------
# Tokenizer helpers
# ------------------------
class TokenCounter:
    def __init__(self, tokenizer_name: Optional[str] = None):
        self.tokenizer_name = tokenizer_name
        self.enc = None
        if tiktoken is not None:
            name = tokenizer_name or "cl100k_base"
            try:
                self.enc = tiktoken.get_encoding(name)
            except Exception:
                try:
                    self.enc = tiktoken.get_encoding("cl100k_base")
                except Exception:
                    self.enc = None

    def count(self, text: str) -> int:
        if self.enc is not None:
            try:
                return len(self.enc.encode(text))
            except Exception:
                pass
        # fallback: approx 1 token ≈ 0.75 words
        return max(1, int(len(re.findall(r"\S+", text)) / 0.75))

# ------------------------
# Data structures
# ------------------------
@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    path: List[str]
    language: str
    tags: List[str]
    cards: List[str]
    text: str
    start_offset: int
    end_offset: int
    source_path: str

# ------------------------
# Parsing & chunking
# ------------------------
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
CARD_NAMES = [
    # Major Arcana
    "Fool","Magician","High Priestess","Empress","Emperor","Hierophant","Lovers","Chariot",
    "Strength","Hermit","Wheel of Fortune","Justice","Hanged Man","Death","Temperance",
    "Devil","Tower","Star","Moon","Sun","Judgement","World",
]
SUITS = ["Wands","Cups","Swords","Pentacles","Coins"]
NUMBERS = [
    "Ace","Two","Three","Four","Five","Six","Seven","Eight","Nine","Ten",
]
DECKS = ["RWS","Rider-Waite","Thoth","TdM","Marseille"]
TOPIC_KEYWORDS = {
    "hermeticism": ["hermetic","hermeticism","hermes","emerald tablet","as above so below"],
    "psychology": ["psychology","jung","archetype","projection","shadow","complex"],
    "kabbalah": ["kabbalah","qabal","sephirot","tree of life","paths"],
    "astrology": ["astrolog","zodiac","planet","house","sign"],
    "numerology": ["numerolog","gematria","number"],
    "ethics": ["ethic","moral","consent","harm"],
    "method": ["agents","motives","kairos","stance","spread","layout","interpret"],
}

BREADCRUMB_SEP = " > "


def sha_short(s: str, n: int = 10) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:n]


def detect_language(text: str, default: str = "und") -> str:
    if detect is None:
        return default
    try:
        return detect(text) or default
    except Exception:
        return default


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="latin-1", errors="ignore")


def iter_blocks_preserve_offsets(text: str) -> Iterable[Tuple[str, int, int]]:
    """Yield (block_text, start_offset, end_offset) for paragraphs and headings.
    Blocks are separated by two or more newlines to keep paragraphs intact.
    """
    pos = 0
    for m in re.finditer(r"(?:\n\s*){2,}", text):
        end = m.start()
        block = text[pos:end]
        if block.strip():
            yield block, pos, end
        pos = m.end()
    tail = text[pos:]
    if tail.strip():
        yield tail, pos, pos + len(tail)


def parse_markdown_structure(text: str) -> List[Tuple[List[str], str, int, int]]:
    """Return a list of (path, block_text, start, end) where path is heading breadcrumb.
    We scan linearly, track current headings, and attach each block to the last seen path.
    """
    lines = text.splitlines(keepends=True)
    headings: List[Tuple[int, str]] = []  # (level, title)
    blocks: List[Tuple[List[str], str, int, int]] = []

    # Precompute line start offsets
    offsets = []
    acc = 0
    for ln in lines:
        offsets.append(acc)
        acc += len(ln)

    current_path: List[str] = []
    buf: List[str] = []
    buf_start = 0

    def flush(end_off: int):
        nonlocal buf, buf_start
        if not buf:
            return
        block_text = ''.join(buf)
        blocks.append((current_path.copy(), block_text, buf_start, end_off))
        buf = []

    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if m:
            # Heading: flush previous text block
            flush(offsets[i])
            level = len(m.group(1))
            title = m.group(2).strip()
            # Update path
            while len(current_path) >= level:
                current_path.pop()
            current_path.append(title)
            buf_start = offsets[i] + len(line)
        else:
            if not buf:
                buf_start = offsets[i]
            buf.append(line)
    flush(acc)
    return blocks


def auto_tags(text: str) -> Tuple[List[str], List[str]]:
    tags: List[str] = []
    cards: List[str] = []
    low = text.lower()

    # Topics
    for tag, kws in TOPIC_KEYWORDS.items():
        if any(kw in low for kw in kws):
            tags.append(tag)

    # Suits / numbers
    for s in SUITS:
        if re.search(rf"\b{s.lower()}\b", low):
            tags.append(f"suit:{s}")
    for n in NUMBERS:
        if re.search(rf"\b{n.lower()}\b", low):
            tags.append(f"number:{n}")

    # Cards (very simple detection; you can replace with a robust lexer later)
    for major in CARD_NAMES:
        if re.search(rf"\b{major.lower()}\b", low):
            cards.append(major)
            tags.append("major")

    # Decks
    for d in DECKS:
        if re.search(rf"\b{d.lower()}\b", low):
            tags.append(f"deck:{d}")

    # Deduplicate preserving order
    def dedup(seq):
        seen = set()
        out = []
        for x in seq:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    return dedup(tags), dedup(cards)


def chunk_blocks(blocks: List[Tuple[List[str], str, int, int]],
                 doc_title: str,
                 doc_id: str,
                 source_path: str,
                 lang_hint: Optional[str],
                 counter: TokenCounter,
                 chunk_size: int,
                 chunk_overlap: int) -> List[Chunk]:
    """Greedy packing of heading-attached blocks until chunk_size, with token overlap.
    """
    chunks: List[Chunk] = []
    cur_text = []
    cur_start = None
    cur_end = None
    cur_path = []

    def cur_tokens() -> int:
        return counter.count("".join(cur_text))

    def finalize_chunk():
        nonlocal cur_text, cur_start, cur_end, cur_path
        if not cur_text:
            return
        text = "".join(cur_text).strip()
        if not text:
            cur_text, cur_start, cur_end = [], None, None
            return
        # Language detection on the body with hint fallback
        lang = lang_hint or detect_language(text, default="und")
        tags, cards = auto_tags(text)
        path = cur_path if cur_path else [doc_title]
        chunk_body = text
        base_id = f"{doc_id}:{cur_start}:{cur_end}"
        chunk_id = sha_short(base_id, 12)
        chunks.append(Chunk(
            chunk_id=chunk_id,
            doc_id=doc_id,
            title=doc_title,
            path=path,
            language=lang,
            tags=tags,
            cards=cards,
            text=chunk_body,
            start_offset=cur_start or 0,
            end_offset=cur_end or 0,
            source_path=source_path,
        ))
        # Prepare overlap: keep tail tokens
        if chunk_overlap > 0 and chunks:
            keep = chunk_overlap
            # Crude token-based overlap by character proportion
            total = counter.count(chunk_body)
            if total > keep:
                ratio = keep / max(1, total)
                cut = max(0, int(len(chunk_body) * (1 - ratio)))
                overlap_tail = chunk_body[cut:]
                cur_text = [overlap_tail]
                cur_start = (cur_end or 0) - len(overlap_tail)
                cur_end = cur_end
            else:
                cur_text, cur_start = [chunk_body], cur_start
        else:
            cur_text, cur_start, cur_end = [], None, None

    for path, text, start, end in blocks:
        # Update path for this block (exclude empty titles)
        path_clean = [p for p in path if p.strip()]
        if not cur_text:
            cur_path = path_clean
            cur_start = start
        # If changing major section, consider flushing early to keep coherence
        if cur_path[:1] != path_clean[:1] and cur_text:
            finalize_chunk()
            cur_path = path_clean
            cur_start = start
        # Append block
        cur_text.append(text)
        cur_end = end
        if cur_tokens() >= chunk_size:
            finalize_chunk()
    # Final tail
    finalize_chunk()
    return chunks


# ------------------------
# Embeddings (optional)
# ------------------------

def make_embeddings(chunks: List[Chunk], model_name: str, batch_size: int = 64):
    from sentence_transformers import SentenceTransformer
    import numpy as np
    import pandas as pd

    model = SentenceTransformer(model_name)
    texts = [c.text for c in chunks]
    vecs = []
    for i in tqdm(range(0, len(texts), batch_size), desc="Embedding"):
        vecs.append(model.encode(texts[i:i+batch_size], show_progress_bar=False, normalize_embeddings=True))
    mat = np.vstack(vecs)
    df = pd.DataFrame(mat)
    df.insert(0, "chunk_id", [c.chunk_id for c in chunks])
    return df


# ------------------------
# Main CLI
# ------------------------

def main():
    ap = argparse.ArgumentParser(description="Marcus RAG Prep Toolkit")
    ap.add_argument("--source", required=True, help="Folder with .md/.txt files")
    ap.add_argument("--out-jsonl", required=True, help="Path to write rag_index.jsonl")
    ap.add_argument("--chunk-size", type=int, default=1000)
    ap.add_argument("--chunk-overlap", type=int, default=180)
    ap.add_argument("--tokenizer", default=None, help="tiktoken encoding name (e.g., cl100k_base)")
    ap.add_argument("--default-lang", default=None, help="Default language code if detection unavailable")
    ap.add_argument("--langs", nargs="*", default=None, help="Whitelist languages (e.g., en es)")
    ap.add_argument("--make-embeddings", action="store_true")
    ap.add_argument("--embedding-model", default="mixedbread-ai/mxbai-embed-large-v1")
    ap.add_argument("--embeddings-out", default=None, help="Path to write embeddings .parquet")
    args = ap.parse_args()

    src = Path(args.source)
    out = Path(args.out_jsonl)
    out.parent.mkdir(parents=True, exist_ok=True)

    counter = TokenCounter(args.tokenizer)

    files: List[Path] = []
    for ext in ("**/*.md", "**/*.markdown", "**/*.txt"):
        files.extend(src.glob(ext))
    files = [f for f in files if f.is_file()]
    if not files:
        print("No files found under", src, file=sys.stderr)
        sys.exit(2)

    print(f"Found {len(files)} files. Parsing & chunking…")
    all_chunks: List[Chunk] = []

    for p in tqdm(files):
        raw = read_text(p)
        # Derive doc title from first H1 or filename
        m = re.search(r"^#\s+(.+)$", raw, flags=re.M)
        title = m.group(1).strip() if m else p.stem
        doc_id = sha_short(str(p.resolve()))
        lang_hint = args.default_lang or (detect_language(raw[:4000]) if args.default_lang is None else args.default_lang)
        blocks = parse_markdown_structure(raw)
        chunks = chunk_blocks(
            blocks=blocks,
            doc_title=title,
            doc_id=doc_id,
            source_path=str(p),
            lang_hint=lang_hint,
            counter=counter,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
        )
        if args.langs:
            chunks = [c for c in chunks if c.language in set(args.langs)]
        all_chunks.extend(chunks)

    print(f"Writing {len(all_chunks)} chunks → {out}")
    with out.open("wb") as f:
        for c in all_chunks:
            obj = asdict(c)
            f.write(dumps(obj))
            f.write(b"\n")

    if args.make_embeddings:
        try:
            import pandas as pd
        except Exception:
            print("pandas is required for embeddings output. Install pandas & pyarrow.", file=sys.stderr)
            sys.exit(3)
        df = make_embeddings(all_chunks, args.embedding_model)
        emb_out = Path(args.embeddings_out or (out.parent / "embeddings.parquet"))
        df.to_parquet(emb_out, index=False)
        print("Embeddings written to", emb_out)

    print("Done.")


if __name__ == "__main__":
    main()
