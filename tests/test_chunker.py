import unittest
import hashlib
from chunker.chunker import chunk_text, create_manual_chunk
from chunker.heuristics import split_by_markdown_headings, detect_anchors

class TestChunker(unittest.TestCase):

    def test_chunk_text(self):
        text = """
# Chapter 1: Introduction

This is the first paragraph of the introduction. It talks about various agents and their motives. The timing of these events is crucial. This sentence is long enough to be part of a chunk. Another sentence follows.

## Section 1.1: Background

Here is some background information. Kairos is an important concept here. More text to make it longer. This is a very long sentence that should be split if it exceeds the word limit. Yet another sentence.

### Subsection 1.1.1

Final paragraph for this section. It discusses motives and agents again.
"""
        file_sha256 = "test_file_hash"
        min_words = 10
        max_words = 30
        overlap_words = 5

        chunks = chunk_text(text, file_sha256, min_words, max_words, overlap_words)

        self.assertGreater(len(chunks), 0, "Should create at least one chunk")

        # Verify that chunks respect markdown headings as hard boundaries
        # The first chunk should start with '# Chapter 1: Introduction'
        self.assertTrue(chunks[0]['content'].startswith("This is the first paragraph"))
        # Verify that the heading itself is NOT included as a chunk due to min_words
        self.assertFalse(any(c['content'].startswith("# Chapter 1") for c in chunks))

        # Verify that chunks are within word limits (approximate check)
        for chunk in chunks:
            word_count = len(chunk['content'].split())
            self.assertGreaterEqual(word_count, min_words)
            self.assertLessEqual(word_count, max_words)

        # Verify anchors are detected
        first_chunk_anchors = chunks[0]['anchors']
        self.assertIn("agents", first_chunk_anchors)
        self.assertIn("motives", first_chunk_anchors)
        self.assertIn("timing", first_chunk_anchors)

        # Verify deterministic IDs
        expected_id_first_chunk = hashlib.sha256(f"{file_sha256}-{chunks[0]['start_offset']}-{chunks[0]['end_offset']}".encode('utf-8')).hexdigest()
        self.assertEqual(chunks[0]['chunk_id'], expected_id_first_chunk)

        # Test overlap logic (this is harder to assert precisely without knowing exact splits)
        # We can check if the start of a subsequent chunk is before the end of the previous one
        # for non-heading-separated chunks.
        # This requires a more complex assertion or a simpler test case.
        # For now, we'll rely on manual inspection or more targeted tests if issues arise.

        # Test create_manual_chunk
    def test_create_manual_chunk(self):
        full_text = "This is a sample text for manual chunking."
        file_sha256 = "manual_test_hash"
        start_offset = 5
        end_offset = 11

        manual_chunk = create_manual_chunk(full_text, file_sha256, start_offset, end_offset)

        self.assertEqual(manual_chunk['content'], "is a s")
        self.assertEqual(manual_chunk['start_offset'], start_offset)
        self.assertEqual(manual_chunk['end_offset'], end_offset)
        self.assertEqual(manual_chunk['lang'], 'en')
        self.assertEqual(manual_chunk['anchors'], [])

        expected_id = hashlib.sha256(f"{file_sha256}-{start_offset}-{end_offset}".encode('utf-8')).hexdigest()
        self.assertEqual(manual_chunk['chunk_id'], expected_id)

    def test_split_by_markdown_headings(self):
        text = "# Title\n\nThis is the first section.\n\n## Subtitle\n\nThis is the second section."
        sections = split_by_markdown_headings(text)
        self.assertEqual(len(sections), 4)
        self.assertEqual(sections[0], "# Title")
        self.assertEqual(sections[1], "This is the first section.")
        self.assertEqual(sections[2], "## Subtitle")
        self.assertEqual(sections[3], "This is the second section.")

    def test_detect_anchors(self):
        text = "This text talks about agents and their motives. The timing is also important."
        anchors = detect_anchors(text)
        self.assertEqual(len(anchors), 3)
        self.assertIn("agents", anchors)
        self.assertIn("motives", anchors)
        self.assertIn("timing", anchors)

if __name__ == '__main__':
    unittest.main()
