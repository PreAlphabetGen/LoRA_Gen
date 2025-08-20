import unittest
import os
from pathlib import Path
from ingest.loader import load_documents
from ingest.normalize import normalize_text

class TestIngest(unittest.TestCase):

    def setUp(self):
        # Create some dummy files for testing
        self.test_dir = Path("test_data")
        self.test_dir.mkdir(exist_ok=True)
        
        self.txt_file = self.test_dir / "test.txt"
        with open(self.txt_file, "w", encoding="utf-8") as f:
            f.write("  This is a   test with   some \u201csmart quotes\u201d and \u2018single quotes\u2019.  ")
            
        self.md_file = self.test_dir / "test.md"
        with open(self.md_file, "w", encoding="utf-8") as f:
            f.write("# This is a   test\n\nSome more \u201ctext\u201d.")

        self.pdf_file = self.test_dir / "test.pdf"
        with open(self.pdf_file, "w") as f:
            f.write("This is a dummy PDF content.") # Not actually a PDF

        self.log_file = self.test_dir / "test.log"
        with open(self.log_file, "w") as f:
            f.write("This is a log file.")

        self.empty_dir = Path("empty_test_data")
        self.empty_dir.mkdir(exist_ok=True)

        self.unsupported_dir = Path("unsupported_test_data")
        self.unsupported_dir.mkdir(exist_ok=True)
        self.unsupported_file = self.unsupported_dir / "unsupported.xyz"
        with open(self.unsupported_file, "w") as f:
            f.write("This is an unsupported file type.")

    def tearDown(self):
        # Clean up the dummy files
        os.remove(self.txt_file)
        os.remove(self.md_file)
        os.remove(self.pdf_file)
        os.remove(self.log_file)
        os.rmdir(self.test_dir)
        os.rmdir(self.empty_dir)
        os.remove(self.unsupported_file)
        os.rmdir(self.unsupported_dir)

    def test_load_documents(self):
        # Test with a directory containing supported files
        documents = load_documents(str(self.test_dir))
        self.assertEqual(len(documents), 2)
        
        # Find the txt and md documents
        txt_doc = next((doc for doc in documents if doc['path'] == str(self.txt_file)), None)
        md_doc = next((doc for doc in documents if doc['path'] == str(self.md_file)), None)

        self.assertIsNotNone(txt_doc)
        self.assertIsNotNone(md_doc)

        # Verify content, raw_content, and lang for txt file
        self.assertEqual(txt_doc['raw_content'], "  This is a   test with   some “smart quotes” and ‘single quotes’.  ")
        self.assertEqual(txt_doc['content'], 'This is a test with some "smart quotes" and \'single quotes\'.')
        self.assertEqual(txt_doc['lang'], 'en')

        # Verify content, raw_content, and lang for md file
        self.assertEqual(md_doc['raw_content'], "# This is a   test\n\nSome more “text”.")
        self.assertEqual(md_doc['content'], '# This is a test Some more "text".')
        self.assertEqual(md_doc['lang'], 'en')

        # Test with an empty directory
        empty_documents = load_documents(str(self.empty_dir))
        self.assertEqual(len(empty_documents), 0)

        # Test with a directory containing only unsupported files
        unsupported_documents = load_documents(str(self.unsupported_dir))
        self.assertEqual(len(unsupported_documents), 0)

    def test_normalize_text(self):
        text = "  This is a   test with   some “smart quotes” and ‘single quotes’.  "
        normalized_text = normalize_text(text)
        self.assertEqual(normalized_text, 'This is a test with some "smart quotes" and \'single quotes\'.')

    def test_extract_structure(self):
        text = """
# Heading 1
Some text here.

## Subheading 1.1
More text.

### Subheading 1.1.1
Even more text.
"""
        from ingest.normalize import extract_structure
        structure = extract_structure(text)
        
        self.assertEqual(len(structure), 3)
        self.assertEqual(structure[0]['level'], 1)
        self.assertEqual(structure[0]['title'], 'Heading 1')
        self.assertEqual(structure[0]['start_offset'], 1)
        self.assertEqual(structure[0]['end_offset'], 12)

        self.assertEqual(structure[1]['level'], 2)
        self.assertEqual(structure[1]['title'], 'Subheading 1.1')
        self.assertEqual(structure[1]['start_offset'], 30)
        self.assertEqual(structure[1]['end_offset'], 47)

        self.assertEqual(structure[2]['level'], 3)
        self.assertEqual(structure[2]['title'], 'Subheading 1.1.1')
        self.assertEqual(structure[2]['start_offset'], 60)
        self.assertEqual(structure[2]['end_offset'], 80)

    def test_detect_language(self):
        from ingest.langdetect import detect_language

        # Test with English text
        self.assertEqual(detect_language("This is an English sentence."), 'en')

        # Test with Spanish text
        self.assertEqual(detect_language("Esta es una oración en español."), 'es')

        # Test with very short text (should default to 'en')
        self.assertEqual(detect_language("hi"), 'en')
        self.assertEqual(detect_language("   "), 'en')
        self.assertEqual(detect_language(""), 'en')

        # Test with text that might cause an exception (e.g., numbers, symbols)
        self.assertEqual(detect_language("12345"), 'en')
        self.assertEqual(detect_language("#$%^&"), 'en')
        self.assertEqual(detect_language("Hello world! How are you?"), 'en') # Should still detect English

if __name__ == '__main__':
    unittest.main()
