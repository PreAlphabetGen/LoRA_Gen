import sqlite3

def get_db_connection(db_path='lora_gen.db'):
    """
    Establishes a connection to the SQLite database.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def create_tables(conn):
    """
    Creates the necessary tables in the database.
    """
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS files (
        file_id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT NOT NULL UNIQUE,
        sha256 TEXT NOT NULL,
        lang TEXT
    )
    """)
    conn.commit()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chunks (
        chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_id INTEGER,
        title TEXT,
        start_offset INTEGER,
        end_offset INTEGER,
        text_sha256 TEXT NOT NULL,
        lang TEXT,
        anchors TEXT NOT NULL DEFAULT '[]',
        status TEXT,
        min_questions INTEGER DEFAULT 8, -- NEW: Per-chunk question count
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (file_id) REFERENCES files (file_id)
    )
    """)
    conn.commit()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        job_id INTEGER PRIMARY KEY AUTOINCREMENT,
        chunk_id INTEGER,
        role TEXT,
        q_hash TEXT,
        status TEXT,
        lease_until DATETIME,
        retries INTEGER,
        provider TEXT,
        params_json TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (chunk_id) REFERENCES chunks (chunk_id)
    )
    """)
    conn.commit()

    samples_table_sql = """
    CREATE TABLE IF NOT EXISTS samples (
        sample_id INTEGER PRIMARY KEY AUTOINCREMENT,
        chunk_id INTEGER,
        q_hash TEXT,
        role TEXT,
        payload_json TEXT,
        payload_hash TEXT,
        tier TEXT,
        approved INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (chunk_id) REFERENCES chunks (chunk_id)
    )
    """
    cursor.execute(samples_table_sql)
    conn.commit()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS failures (
        failure_id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER,
        reason TEXT,
        payload TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (job_id) REFERENCES jobs (job_id)
    )
    """)
    conn.commit()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS metrics (
        ts DATETIME DEFAULT CURRENT_TIMESTAMP,
        provider TEXT,
        role TEXT,
        latency_ms INTEGER,
        tokens_in INTEGER,
        tokens_out INTEGER,
        success INTEGER
    )
    """)
    conn.commit()
