import os
from pathlib import Path
from typing import List, Dict
from ingest.normalize import normalize_text # Import normalize_text
from ingest.langdetect import detect_language # Import detect_language

def load_documents(path: str) -> List[Dict[str, str]]:
    """
    Loads documents from the given path.
    Supports .txt and .md files.
    Returns a list of dictionaries, each containing path, content (normalized),
    raw_content, and detected language.
    """
    documents = []
    for file_path in Path(path).rglob('*'):
        if file_path.is_file() and file_path.suffix in ['.txt', '.md']:
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_content = f.read()
                normalized_content = normalize_text(raw_content)
                language = detect_language(normalized_content) # Detect language on normalized content

                documents.append({
                    "path": str(file_path),
                    "content": normalized_content, # Store normalized content
                    "raw_content": raw_content,    # Store raw content for structural parsing
                    "lang": language
                })
    return documents
