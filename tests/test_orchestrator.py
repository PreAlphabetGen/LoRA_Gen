import unittest
from unittest.mock import patch, MagicMock
import sqlite3
import os
import json
from orchestrator.router import Router
from orchestrator.runner import Runner
from orchestrator.metrics import MetricsTracker
from store.db import get_db_connection, create_tables

class TestOrchestrator(unittest.TestCase):

    def setUp(self):
        self.db_path = ':memory:' # Use in-memory database for testing
        self.conn = get_db_connection(self.db_path)
        create_tables(self.conn)

        self.artifacts_path = 'test_artifacts'
        os.makedirs(self.artifacts_path, exist_ok=True)

    def tearDown(self):
        self.conn.close()
        if os.path.exists(self.artifacts_path):
            for item in os.listdir(self.artifacts_path):
                os.remove(os.path.join(self.artifacts_path, item))
            os.rmdir(self.artifacts_path)

    # Test for orchestrator/router.py
    @patch('orchestrator.router.yaml.safe_load')
    @patch('os.getenv', return_value='dummy_key')
    def test_router_get_provider(self, mock_getenv, mock_safe_load):
        mock_safe_load.return_value = {
            'roles': {
                'questioner': {'provider': 'gemini'}
            }
        }
        router = Router()
        provider = router.get_provider('questioner')
        self.assertIsNotNone(provider)
        self.assertEqual(provider.__class__.__name__, 'GeminiProvider')

    # Test for orchestrator/runner.py
    @patch('orchestrator.runner.Router')
    @patch('orchestrator.runner.ArtifactStore')
    @patch('orchestrator.runner.get_db_connection')
    @patch('orchestrator.runner.create_tables')
    def test_runner_run_job_success(self, mock_create_tables, mock_get_db_connection, mock_artifact_store, mock_router):
        # Mock database connection and cursor
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_get_db_connection.return_value = mock_conn
        
        # Mock router to return a mock provider
        mock_provider = MagicMock()
        mock_provider.generate_json.return_value = "test_json_payload"
        mock_router.return_value.get_provider.return_value = mock_provider

        # Mock artifact store
        mock_artifact_store.return_value.put.return_value = "test_hash"

        # Mock validator to return True
        with patch('orchestrator.runner.validate_questioner_output', return_value=True):
            runner = Runner(db_path=self.db_path, artifacts_path=self.artifacts_path)
            
            # Insert a dummy chunk for the job
            runner.conn.execute("INSERT INTO chunks (chunk_id, text_sha256) VALUES (?, ?)", (1, "chunk_hash"))
            runner.conn.commit()

            job = {'job_id': 1, 'role': 'questioner', 'chunk_id': 1}
            runner.run_job(job)

            mock_provider.generate_json.assert_called_once()
            mock_artifact_store.return_value.put.assert_called_once()
            
            # Check calls to execute
            calls = mock_cursor.execute.call_args_list
            self.assertEqual(len(calls), 3) # Expect three calls: 1 in setUp, 2 in run_job

            # Check INSERT call
            insert_call_args, insert_call_kwargs = calls[1]
            self.assertEqual(" ".join(insert_call_args[0].split()).strip(), "INSERT INTO samples (chunk_id, q_hash, payload_json, tier, approved) VALUES (?, ?, ?, ?, ?)")
            self.assertEqual(insert_call_args[1], (1, "test_hash", json.dumps("test_json_payload"), "bronze", 1))

            # Check UPDATE call
            update_call_args, update_call_kwargs = calls[2]
            self.assertEqual(" ".join(update_call_args[0].split()).strip(), "UPDATE jobs SET status = ?, payload_hash = ? WHERE job_id = ?")
            self.assertEqual(update_call_args[1], ("completed", "test_hash", 1))

    # Test for orchestrator/metrics.py
    @patch('orchestrator.metrics.get_db_connection')
    def test_metrics_tracker_record_metric(self, mock_get_db_connection):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_get_db_connection.return_value = mock_conn

        tracker = MetricsTracker(db_path=self.db_path)
        tracker.record_metric("gemini", "writer", 100, 50, 20, True)

        mock_cursor.execute.assert_called_once_with(
            """
            INSERT INTO metrics (provider, role, latency_ms, tokens_in, tokens_out, success)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("gemini", "writer", 100, 50, 20, 1))

if __name__ == '__main__':
    unittest.main()
