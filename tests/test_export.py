import unittest
import os
import sqlite3
import json
from pathlib import Path
from store.db import get_db_connection, create_tables
from export.merge import merge_samples
from export.manifest import create_manifest

class TestExport(unittest.TestCase):

    def setUp(self):
        self.db_path = ':memory:' # Use in-memory database for testing
        self.conn = get_db_connection(self.db_path)
        create_tables(self.conn)

        self.output_file = 'test_output.jsonl'
        self.manifest_file = 'test_manifest.json'

    def tearDown(self):
        self.conn.close()
        if os.path.exists(self.output_file):
            os.remove(self.output_file)
        if os.path.exists(self.manifest_file):
            os.remove(self.manifest_file)

    def test_merge_samples(self):
        # Insert some dummy samples
        cursor = self.conn.cursor()
        cursor.execute("INSERT INTO samples (chunk_id, q_hash, payload_json, tier, approved) VALUES (?, ?, ?, ?, ?)",
                       (1, "hash1", '{"id": 1, "content": "approved sample 1"}', "gold", 1))
        cursor.execute("INSERT INTO samples (chunk_id, q_hash, payload_json, tier, approved) VALUES (?, ?, ?, ?, ?)",
                       (2, "hash2", '{"id": 2, "content": "rejected sample 1"}', "bronze", 0))
        cursor.execute("INSERT INTO samples (chunk_id, q_hash, payload_json, tier, approved) VALUES (?, ?, ?, ?, ?)",
                       (3, "hash3", '{"id": 3, "content": "approved sample 2"}', "gold", 1))
        self.conn.commit()

        merge_samples(conn=self.conn, output_file=self.output_file)

        self.assertTrue(os.path.exists(self.output_file))
        with open(self.output_file, 'r') as f:
            lines = f.readlines()
            self.assertEqual(len(lines), 2)
            self.assertIn('{"id": 1, "content": "approved sample 1"}\n', lines)
            self.assertIn('{"id": 3, "content": "approved sample 2"}\n', lines)

    def test_create_manifest(self):
        # Insert some dummy data for samples, failures, and metrics
        cursor = self.conn.cursor()
        cursor.execute("INSERT INTO samples (chunk_id, q_hash, payload_json, tier, approved) VALUES (?, ?, ?, ?, ?)",
                       (1, "hash1", '{"id": 1}', "gold", 1))
        cursor.execute("INSERT INTO samples (chunk_id, q_hash, payload_json, tier, approved) VALUES (?, ?, ?, ?, ?)",
                       (2, "hash2", '{"id": 2}', "bronze", 0))
        cursor.execute("INSERT INTO failures (job_id, reason, payload) VALUES (?, ?, ?)",
                       (1, "validation_error", "payload1"))
        cursor.execute("INSERT INTO failures (job_id, reason, payload) VALUES (?, ?, ?)",
                       (2, "api_error", "payload2"))
        cursor.execute("INSERT INTO failures (job_id, reason, payload) VALUES (?, ?, ?)",
                       (3, "validation_error", "payload3"))
        cursor.execute("INSERT INTO metrics (provider, role, latency_ms, tokens_in, tokens_out, success) VALUES (?, ?, ?, ?, ?, ?)",
                       ("gemini", "writer", 100, 50, 20, 1))
        cursor.execute("INSERT INTO metrics (provider, role, latency_ms, tokens_in, tokens_out, success) VALUES (?, ?, ?, ?, ?, ?)",
                       ("anthropic", "critic", 200, 100, 40, 0))
        self.conn.commit()

        create_manifest(conn=self.conn, manifest_file=self.manifest_file)

        self.assertTrue(os.path.exists(self.manifest_file))
        with open(self.manifest_file, 'r') as f:
            manifest = json.load(f)
            self.assertEqual(manifest['counts']['kept'], 1)
            self.assertEqual(manifest['counts']['rejected'], 1)
            self.assertEqual(manifest['provider_stats']['gemini']['count'], 1)
            self.assertEqual(manifest['provider_stats']['anthropic']['count'], 1)
            self.assertEqual(manifest['rejection_reasons']['validation_error'], 2)
            self.assertEqual(manifest['rejection_reasons']['api_error'], 1)

if __name__ == '__main__':
    unittest.main()
