import sqlite3
import time
from store.db import get_db_connection
from utils.app_context import app_context

class MetricsTracker:
    """
    A class to track and record metrics in the database.
    """
    def __init__(self, db_path='lora_gen.db', tui_state=None):
        self.db_path = db_path
        self.conn = get_db_connection(self.db_path)
        self.successful_metrics_count = 0
        self.start_time = time.time()
        self.tui_state = tui_state

    def record_metric(self, provider: str, role: str, latency_ms: int, tokens_in: int, tokens_out: int, success: bool):
        """
        Records a single metric entry in the database.
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO metrics (provider, role, latency_ms, tokens_in, tokens_out, success)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (provider, role, latency_ms, tokens_in, tokens_out, 1 if success else 0))
        self.conn.commit()

        if success and self.tui_state:
            self.successful_metrics_count += 1
            elapsed_time = time.time() - self.start_time
            if elapsed_time > 0:
                throughput = (self.successful_metrics_count / elapsed_time) * 60 # per minute
                app_context.tui_state.update_throughput(throughput)

    def close(self):
        """
        Closes the database connection.
        """
        if self.conn:
            self.conn.close()
            self.conn = None
