import sqlite3
import json

def merge_samples(conn, output_file='final.train.jsonl'):
    """
    Merges all approved samples into a single JSONL file.
    """
    cursor = conn.cursor()

    cursor.execute("SELECT payload_json FROM samples WHERE approved = 1 AND tier = 'gold'")
    approved_samples = cursor.fetchall()

    with open(output_file, 'w') as f:
        for sample in approved_samples:
            f.write(sample['payload_json'] + '\n')
