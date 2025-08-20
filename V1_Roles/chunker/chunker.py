import re
import hashlib
import json
from typing import List, Dict
from .heuristics import split_by_markdown_headings, detect_anchors

def chunk_text(
    text: str,
    file_sha256: str,
    min_words: int = 300,
    max_words: int = 1500,
    overlap_words: int = 80,
    language: str = 'en',
    min_questions: int = 8  # NEW: Accept min_questions
) -> List[Dict]:
    """
    Chunks the given text into smaller pieces, respecting Markdown headings,
    sentence boundaries, and implementing overlap.
    """
    all_chunks_data = []
    sentence_pattern = re.compile(r'(?<=[.!?])\s+')

    sections_with_offsets = []
    current_offset = 0
    for section_content in split_by_markdown_headings(text):
        start_of_section = text.find(section_content, current_offset)
        if start_of_section != -1:
            sections_with_offsets.append((section_content, start_of_section))
            current_offset = start_of_section + len(section_content)
        else:
            sections_with_offsets.append((section_content, current_offset))
            current_offset += len(section_content)

    for section_content, section_global_offset in sections_with_offsets:
        sentences = sentence_pattern.split(section_content)
        if not sentences or (len(sentences) == 1 and not sentences[0]):
            continue

        current_sentence_idx = 0
        while current_sentence_idx < len(sentences):
            chunk_sentences = []
            word_count = 0
            
            temp_sentence_idx = current_sentence_idx
            while temp_sentence_idx < len(sentences):
                sentence_to_add = sentences[temp_sentence_idx]
                sentence_word_count = len(sentence_to_add.split())

                if word_count + sentence_word_count > max_words and chunk_sentences:
                    break

                chunk_sentences.append(sentence_to_add)
                word_count += sentence_word_count
                temp_sentence_idx += 1

            chunk_content = " ".join(chunk_sentences).strip()
            
            if chunk_content and len(chunk_content.split()) >= min_words:
                start_offset = text.find(chunk_sentences[0], section_global_offset)
                end_offset = text.find(chunk_sentences[-1], start_offset) + len(chunk_sentences[-1])
                
                chunk_id = hashlib.sha256(f"{file_sha256}-{start_offset}-{end_offset}".encode('utf-8')).hexdigest()

                all_chunks_data.append({
                    "chunk_id": chunk_id,
                    "content": chunk_content,
                    "start_offset": start_offset,
                    "end_offset": end_offset,
                    "lang": language,
                    "anchors": detect_anchors(chunk_content),
                    "min_questions": min_questions  # NEW: Store min_questions
                })

            if temp_sentence_idx >= len(sentences):
                break

            overlap_word_count = 0
            next_start_sentence_idx = temp_sentence_idx - 1
            
            while next_start_sentence_idx >= current_sentence_idx:
                overlap_word_count += len(sentences[next_start_sentence_idx].split())
                if overlap_word_count >= overlap_words:
                    break
                next_start_sentence_idx -= 1
            
            current_sentence_idx = max(current_sentence_idx + 1, next_start_sentence_idx)

    return all_chunks_data

def create_manual_chunk(
    full_text: str,
    file_sha256: str,
    start_offset: int,
    end_offset: int,
    language: str = 'en',
    min_questions: int = 8  # NEW: Accept min_questions
) -> Dict:
    """
    Creates a single chunk from a specified text range.
    """
    chunk_content = full_text[start_offset:end_offset].strip()
    chunk_id = hashlib.sha256(f"{file_sha256}-{start_offset}-{end_offset}".encode('utf-8')).hexdigest()
    return {
        "chunk_id": chunk_id,
        "content": chunk_content,
        "start_offset": start_offset,
        "end_offset": end_offset,
        "lang": language,
        "anchors": detect_anchors(chunk_content),
        "min_questions": min_questions  # NEW: Store min_questions
    }
