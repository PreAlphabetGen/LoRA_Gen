import asyncio
import sqlite3
import json
import time
import yaml
import datetime
from datetime import timedelta
import socket
import os
from store.db import get_db_connection
from orchestrator.router import Router
from roles import questioner, writer, critic, rewriter, redteam # Modified
from qc.validate import validate_questioner_output, validate_writer_output, validate_critic_output, validate_redteam_output
from store.artifacts import ArtifactStore
from orchestrator.metrics import MetricsTracker
from utils.app_context import app_context
from pydantic import ValidationError
import hashlib # Added

class Runner:
    """
    A class to run the data generation pipeline asynchronously.
    """
    def __init__(self, db_path='lora_gen.db', artifacts_path='artifacts', config_path='config.yaml', num_workers=10, tui_state=None):
        self.db_path = db_path
        self.config_path = config_path
        self.router = Router(config_path=self.config_path)
        self.artifact_store = ArtifactStore(artifacts_path)
        self.metrics_tracker = MetricsTracker(db_path=self.db_path, tui_state=app_context.tui_state)
        self.job_queue = asyncio.Queue()
        self.num_workers = num_workers
        self.tui_state = tui_state
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        self.role_prompts = {
            "questioner": questioner.PROMPT,
            "writer": writer.PROMPT, # Added
            "critic": critic.PROMPT, # Added
            "rewriter": rewriter.PROMPT, # Added
            "redteam": redteam.PROMPT, # Added
        }
        self.role_validators = {
            "questioner": validate_questioner_output,
            "writer": validate_writer_output,
            "critic": validate_critic_output,
            "rewriter": validate_writer_output,
            "redteam": validate_redteam_output,
        }
        self._paused = False

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def get_chunk_details(self, chunk_id):
        conn = get_db_connection(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT text_sha256, min_questions FROM chunks WHERE chunk_id = ?", (chunk_id,))
        chunk_row = cursor.fetchone()
        conn.close()
        if chunk_row:
            text = self.artifact_store.get(chunk_row['text_sha256']).decode('utf-8')
            min_questions = chunk_row['min_questions']
            return text, min_questions
        return None, None

    async def run_job(self, job):
        """
        Runs a single job asynchronously.
        """
        conn = get_db_connection(self.db_path)
        cursor = conn.cursor()
        provider_name = self.router.role_to_provider.get(job['role'])
        try:
            role = job['role']
            chunk_id = job['chunk_id']
            chunk_text, min_questions = self.get_chunk_details(chunk_id)
            
            if not chunk_text:
                # Handle case where chunk text is not found
                return

            provider = await self.router.get_provider(role)
            prompt_template = self.role_prompts.get(role)

            if role == "questioner":
                prompt = prompt_template.format(min_questions=min_questions)
            else:
                prompt = prompt_template

            prompt_bundle = {role: {"prompt": f"{prompt}\n\nPassage: {chunk_text}"}}
            generated_json = None
            is_valid = False
            
            try:
                generated_json, latency, tokens_in, tokens_out = await provider.generate_json(role, prompt_bundle)
                validator = self.role_validators.get(role)
                # Pass chunk_id to validator for per-chunk rule checks
                is_valid = validator and validator(generated_json, chunk_text=chunk_text, chunk_id=chunk_id)
                if not is_valid:
                    raise ValueError("Validation failed.")
                self.router.record_success(provider_name)
            except (ValidationError, ValueError) as e:
                self.router.record_failure(provider_name)
                # Handle validation failure
            except Exception as e:
                self.router.record_failure(provider_name)
                # Handle other exceptions

            if generated_json and is_valid:
                # Process successful generation
                payload_str = json.dumps(generated_json)
                artifact_hash = self.artifact_store.put(payload_str.encode('utf-8'))
                cursor.execute("INSERT INTO samples (chunk_id, role, payload_json, payload_hash, tier, approved) VALUES (?, ?, ?, ?, ?, ?)",
                               (chunk_id, role, payload_str, artifact_hash, "bronze", 0))
                cursor.execute("UPDATE jobs SET status = 'completed', payload_hash = ? WHERE job_id = ?", (artifact_hash, job['job_id']))
                conn.commit()
                if self.tui_state:
                    self.tui_state.update_chunk_status("in_progress", self.tui_state.chunk_status["in_progress"] - 1)
                    self.tui_state.update_chunk_status("done", self.tui_state.chunk_status["done"] + 1)
            else:
                # Handle failed generation
                # Assuming job status is updated to 'failed' or 'exhausted_retries' elsewhere
                # For now, let's add a placeholder for failed jobs
                if self.tui_state:
                    self.tui_state.update_chunk_status("in_progress", self.tui_state.chunk_status["in_progress"] - 1)
                    self.tui_state.update_chunk_status("failed", self.tui_state.chunk_status["failed"] + 1)

        finally:
            self.router.record_completion(provider_name)
            conn.close()

    async def worker(self, name):
        while True:
            job = await self.job_queue.get()
            await self.run_job(job)
            self.job_queue.task_done()

    async def run(self):
        workers = [asyncio.create_task(self.worker(f"Worker-{i}")) for i in range(self.num_workers)]
        conn = get_db_connection(self.db_path)
        cursor = conn.cursor()
        try:
            while True:
                if self._paused:
                    await asyncio.sleep(1)
                    continue

                # Step 1: Find pending chunks that don't have jobs yet
                cursor.execute("""
                    SELECT c.chunk_id, c.min_questions
                    FROM chunks c
                    LEFT JOIN jobs j ON c.chunk_id = j.chunk_id
                    WHERE c.status = 'pending' AND j.job_id IS NULL
                """,)
                new_pending_chunks = cursor.fetchall()

                for chunk_data in new_pending_chunks:
                    chunk_id = chunk_data['chunk_id']
                    min_questions = chunk_data['min_questions'] # Get min_questions from chunk

                    # Create jobs for each role for this chunk
                    for role in self.role_prompts.keys(): # Iterate through all defined roles
                        # For questioner, q_hash can be based on min_questions
                        # For others, it can be based on the chunk_id and role
                        q_hash = hashlib.sha256(f"{chunk_id}-{role}-{min_questions}".encode('utf-8')).hexdigest() if role == "questioner" else hashlib.sha256(f"{chunk_id}-{role}".encode('utf-8')).hexdigest()

                        cursor.execute("""
                            INSERT INTO jobs (chunk_id, role, q_hash, status, retries)
                            VALUES (?, ?, ?, ?, ?)
                        """, (chunk_id, role, q_hash, "pending", 0))
                        conn.commit()
                        # After inserting a new job, update TUIState
                        if self.tui_state:
                            self.tui_state.update_chunk_status("pending", self.tui_state.chunk_status["pending"] + 1)
                        # Update chunk status to 'processing' or similar if all jobs are created
                        # For now, we'll leave it as 'pending' until jobs are completed

                # Step 2: Fetch and process existing pending jobs (original logic)
                cursor.execute("SELECT * FROM jobs WHERE status = 'pending' ORDER BY created_at ASC")
                jobs_to_consider = cursor.fetchall()

                if not jobs_to_consider:
                    await asyncio.sleep(5)
                    continue

                for job_data in jobs_to_consider:
                    job = dict(job_data)
                    cursor.execute("UPDATE jobs SET status = 'in_progress' WHERE job_id = ?", (job['job_id'],))
                    conn.commit()
                    if cursor.rowcount == 1:
                        await self.job_queue.put(job)
                        # After updating job to in_progress, update TUIState
                        if self.tui_state:
                            self.tui_state.update_chunk_status("pending", self.tui_state.chunk_status["pending"] - 1)
                            self.tui_state.update_chunk_status("in_progress", self.tui_state.chunk_status["in_progress"] + 1)
                
                await asyncio.sleep(1)
        finally:
            conn.close()
            await self.job_queue.join()
            for w in workers:
                w.cancel()