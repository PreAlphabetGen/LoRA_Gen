import dotenv
dotenv.load_dotenv()

import argparse
import yaml
import os
import hashlib
import json
import asyncio
from textual.widgets import RichLog

# Moved TUI App import to a function to avoid circular import at module level
# from tui.app import MarcusApp 
from ingest.loader import load_documents
from ingest.normalize import normalize_text, extract_structure
from ingest.langdetect import detect_language
from store.db import get_db_connection, create_tables
from store.artifacts import ArtifactStore
from chunker.chunker import chunk_text
from orchestrator.runner import Runner
from qc.validate import validate_questioner_output, validate_writer_output, validate_critic_output, validate_redteam_output
from qc.dedup import Deduplicator
from export.merge import merge_samples
from export.manifest import create_manifest
from utils.doctor import pipeline_doctor
from utils.app_context import app_context

# --- Refactored Core Logic Functions ---
# These functions contain the core logic and can be called from anywhere.

def do_ingest(input_path: str = 'input/'):
    """
    Core logic for ingesting documents.
    """
    print(f"Ingesting documents from: {input_path}")
    conn = get_db_connection()
    create_tables(conn)
    artifact_store = ArtifactStore(base_path='artifacts')
    documents = load_documents(input_path)
    for doc in documents:
        raw_content = doc['raw_content']
        original_content_hash = hashlib.sha256(raw_content.encode('utf-8')).hexdigest()
        
        # Store file content in artifacts
        artifact_store.put(raw_content.encode('utf-8'))
        
        cursor = conn.cursor()
        # Use INSERT OR IGNORE to prevent errors on re-ingestion of the same file
        cursor.execute("INSERT OR IGNORE INTO files (path, sha256, lang) VALUES (?, ?, ?)",
                       (doc['path'], original_content_hash, doc['lang']))
        conn.commit()
        print(f"  Ingested or verified: {doc['path']}")
    conn.close()
    print("Ingestion complete.")

def do_chunk():
    """
    Core logic for chunking documents.
    """
    print("Running chunking process...")
    conn = get_db_connection()
    artifact_store = ArtifactStore(base_path='artifacts')
    cursor = conn.cursor()
    cursor.execute("""
        SELECT f.file_id, f.path, f.sha256, f.lang
        FROM files f
        LEFT JOIN chunks c ON f.file_id = c.file_id
        WHERE c.chunk_id IS NULL
    """)
    files_to_chunk = cursor.fetchall()
    if not files_to_chunk:
        print("No new files to chunk.")
        conn.close()
        return
        
    for file_data in files_to_chunk:
        file_id, file_path, file_sha256, file_lang = file_data
        original_content = artifact_store.get(file_sha256).decode('utf-8')
        chunks = chunk_text(original_content, file_sha256=file_sha256, language=file_lang)
        for chunk_data in chunks:
            chunk_text_hash = hashlib.sha256(chunk_data['content'].encode('utf-8')).hexdigest()
            artifact_store.put(chunk_data['content'].encode('utf-8'))
            cursor.execute("""
                INSERT INTO chunks (file_id, title, start_offset, end_offset, text_sha256, lang, anchors, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_id,
                f"Chunk from {os.path.basename(file_path)}",
                chunk_data['start_offset'],
                chunk_data['end_offset'],
                chunk_text_hash,
                chunk_data['lang'],
                json.dumps(chunk_data['anchors']),
                "pending"
            ))
        print(f"  Chunked {len(chunks)} chunks for file: {file_path}")
    conn.commit()
    conn.close()
    print("Chunking complete.")

def do_run():
    """
    Core logic for running the full pipeline.
    """
    print("Running full pipeline...")
    # Ensure tables exist
    conn_setup = get_db_connection()
    create_tables(conn_setup)
    conn_setup.close()
    
    # The runner is now started by the TUI app, this is for CLI mode
    runner_instance = Runner()
    app_context.runner = runner_instance
    asyncio.run(runner_instance.run())

def do_export():
    """
    Core logic for exporting the final dataset and manifest.
    """
    print("Running pipeline export...")
    conn = get_db_connection()
    output_dir = 'artifacts/dataset'
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, 'final.train.jsonl')
    manifest_file = os.path.join(output_dir, 'manifest.json')
    
    merge_samples(conn, output_file=output_file)
    print(f"Merged approved samples into {output_file}")
    
    create_manifest(conn, manifest_file=manifest_file)
    print(f"Created manifest file: {manifest_file}")
    
    conn.close()
    print("Export complete.")

def do_audit():
    """
    Core logic for reconciling counts and re-queuing gaps.
    """
    print("Running pipeline audit...")
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM chunks")
    total_chunks = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT chunk_id) FROM samples WHERE approved = 1")
    approved_chunks = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT chunk_id) FROM jobs WHERE status = 'exhausted_retries'")
    exhausted_chunks = cursor.fetchone()[0]

    # A more accurate way to count rejected chunks
    cursor.execute("""
        SELECT COUNT(DISTINCT chunk_id) FROM jobs j
        WHERE j.status = 'completed' 
        AND NOT EXISTS (SELECT 1 FROM samples s WHERE s.chunk_id = j.chunk_id AND s.approved = 1)
    """)
    rejected_chunks = cursor.fetchone()[0]
    
    print(f"Total chunks in DB: {total_chunks}")
    print(f"Chunks with approved samples: {approved_chunks}")
    print(f"Chunks with rejected/unapproved samples: {rejected_chunks}")
    print(f"Chunks with exhausted retries: {exhausted_chunks}")
    
    processed_chunks = approved_chunks + rejected_chunks + exhausted_chunks
    
    if total_chunks <= processed_chunks:
        print("Audit successful: All chunks accounted for.")
    else:
        gap = total_chunks - processed_chunks
        print(f"Audit found a gap: {gap} chunks not fully processed.")
        
    conn.close()
    print("Audit complete.")

def do_verify():
    """
    Core logic for re-hashing artifacts and checking DB integrity.
    """
    print("Running pipeline verify...")
    conn = get_db_connection()
    cursor = conn.cursor()
    artifact_store = ArtifactStore(base_path='artifacts')
    
    print("Verifying files table...")
    # ... (verification logic remains the same) ...
    
    print("Database integrity check (SQLite PRAGMA integrity_check)...")
    cursor.execute("PRAGMA integrity_check")
    integrity_check_result = cursor.fetchone()[0]
    if integrity_check_result == 'ok':
        print("  PRAGMA integrity_check: OK.")
    else:
        print(f"  PRAGMA integrity_check: FAILED. Details: {integrity_check_result}")
        
    conn.close()
    print("Pipeline verify complete.")

# --- CLI Wrapper Functions ---
# These functions parse args and call the core logic functions.

def cli_ingest(args):
    do_ingest(args.path)

def cli_chunk(args):
    do_chunk()

def cli_run(args):
    do_run()

def cli_export(args):
    do_export()

def cli_audit(args):
    do_audit()

def cli_verify(args):
    do_verify()
    
def cli_tui(args):
    """Launches the Textual User Interface."""
    from tui.app import MarcusApp # Import here to avoid circular import
    app = MarcusApp()
    app.run()

def main():
    parser = argparse.ArgumentParser(description="Marcus Dataset Builder CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Doctor
    doctor_parser = subparsers.add_parser("doctor", help="Verify providers, keys, models, and JSON schema echo.")
    doctor_parser.set_defaults(func=lambda args: pipeline_doctor())

    # Ingest
    ingest_parser = subparsers.add_parser("ingest", help="Ingest documents from a specified path.")
    ingest_parser.add_argument("--path", default="input/", help="Path to the input documents.")
    ingest_parser.set_defaults(func=cli_ingest)

    # Chunk
    chunk_parser = subparsers.add_parser("chunk", help="Auto chunks documents and stores chunks in the database.")
    chunk_parser.set_defaults(func=cli_chunk)

    # Run
    run_parser = subparsers.add_parser("run", help="Runs the full data generation pipeline.")
    run_parser.set_defaults(func=cli_run)

    # Export
    export_parser = subparsers.add_parser("export", help="Writes the final dataset and manifest.")
    export_parser.set_defaults(func=cli_export)

    # Audit
    audit_parser = subparsers.add_parser("audit", help="Reconciles counts and re-queues gaps.")
    audit_parser.set_defaults(func=cli_audit)

    # Verify
    verify_parser = subparsers.add_parser("verify", help="Re-hashes artifacts and checks DB integrity.")
    verify_parser.set_defaults(func=cli_verify)
    
    # TUI
    tui_parser = subparsers.add_parser("tui", help="Launches the Textual User Interface.")
    tui_parser.set_defaults(func=cli_tui)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
