import unittest
import os
import sqlite3
from pathlib import Path
from store.db import get_db_connection, create_tables
from store.artifacts import ArtifactStore

class TestStore(unittest.TestCase):

    def setUp(self):
        # For db.py tests, use an in-memory database
        self.conn = get_db_connection(':memory:')
        create_tables(self.conn)

        # For artifacts.py tests, use a temporary directory
        self.temp_dir = Path("temp_artifacts")
        self.temp_dir.mkdir(exist_ok=True)
        self.artifact_store = ArtifactStore(str(self.temp_dir))

    def tearDown(self):
        self.conn.close()
        # Clean up temporary artifact directory
        for item in self.temp_dir.iterdir():
            os.remove(item)
        os.rmdir(self.temp_dir)

    def test_db_connection_and_table_creation(self):
        cursor = self.conn.cursor()
        # Check if tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        table_names = [table['name'] for table in tables]
        
        expected_tables = ['files', 'chunks', 'jobs', 'samples', 'failures', 'metrics']
        for table in expected_tables:
            self.assertIn(table, table_names)

    def test_artifact_store_put_and_get(self):
        content = b"This is some test content."
        content_hash = self.artifact_store.put(content)
        
        self.assertIsNotNone(content_hash)
        self.assertEqual(len(content_hash), 64) # SHA256 hash length
        
        retrieved_content = self.artifact_store.get(content_hash)
        self.assertEqual(retrieved_content, content)

    def test_artifact_store_put_existing_content(self):
        content = b"Existing content."
        hash1 = self.artifact_store.put(content)
        hash2 = self.artifact_store.put(content) # Put same content again
        
        self.assertEqual(hash1, hash2)
        # Check that only one file was created
        self.assertEqual(len(list(self.temp_dir.iterdir())), 1)

if __name__ == '__main__':
    unittest.main()
