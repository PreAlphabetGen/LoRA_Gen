import re
from typing import List

def split_by_markdown_headings(text: str) -> List[str]:
    """
    Splits text by markdown headings.
    """
    # Regex to find markdown headings
    heading_pattern = re.compile(r'^#+ .+$', re.MULTILINE)
    
    sections = []
    last_end = 0
    
    for match in heading_pattern.finditer(text):
        start, end = match.span()
        if start > last_end:
            sections.append(text[last_end:start].strip())
        sections.append(text[start:end].strip())
        last_end = end
        
    if last_end < len(text):
        sections.append(text[last_end:].strip())
        
    return sections

def detect_anchors(text: str) -> List[str]:
    """
    Detects anchors in the text.
    Anchors are: agents, motives, timing, kairos.
    """
    anchors = []
    patterns = ["agents", "motives", "timing", "kairos"]
    for pattern in patterns:
        if re.search(r'\b' + pattern + r'\b', text, re.IGNORECASE):
            anchors.append(pattern)
    return anchors
