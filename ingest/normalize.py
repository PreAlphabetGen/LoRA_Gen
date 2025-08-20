import unicodedata
import re
from typing import List, Dict, Tuple

def normalize_text(text: str) -> str:
    """
    Performs basic text normalization:
    - Unicode normalization (NFC)
    - Replaces smart quotes with standard quotes
    - Normalizes whitespace
    """
    # Unicode normalization
    text = unicodedata.normalize('NFC', text)

    # Replace smart quotes
    text = text.replace('“', '"').replace('”', '"')
    text = text.replace('‘', "'").replace('’', "'")

    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    return text

def extract_structure(text: str) -> List[Dict[str, any]]:
    """
    Extracts Markdown heading structure from the given text.
    Returns a list of dictionaries, each with level, title, start_offset, and end_offset.
    """
    structure = []
    
    # Regex to find markdown headings (e.g., # Heading, ## Subheading)
    heading_pattern = re.compile(r'^(#+)\s*(.+)$', re.MULTILINE)
    
    for match in heading_pattern.finditer(text):
        level = len(match.group(1)) # Number of '#' characters
        title = match.group(2).strip()
        start_offset = match.start()
        end_offset = match.end()
        structure.append({
            "level": level,
            "title": title,
            "start_offset": start_offset,
            "end_offset": end_offset
        })
    return structure