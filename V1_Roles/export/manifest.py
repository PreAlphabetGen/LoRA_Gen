import json
from datetime import datetime
from store.db import get_db_connection
import yaml
import hashlib

def create_manifest(conn, manifest_file='manifest.json', config_path='config.yaml'):
    """
    Creates a manifest file with dataset statistics.
    """
    cursor = conn.cursor()

    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Get counts
    cursor.execute("SELECT COUNT(*) FROM samples WHERE approved = 1 AND tier = 'gold'")
    kept_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM samples WHERE approved = 0")
    rejected_count = cursor.fetchone()[0]

    # Get per-provider stats
    cursor.execute("SELECT provider, COUNT(*) as count, AVG(latency_ms) as avg_latency FROM metrics GROUP BY provider")
    provider_stats = {row['provider']: {'count': row['count'], 'avg_latency': row['avg_latency']} for row in cursor.fetchall()}

    # Get rejection reasons histogram
    cursor.execute("SELECT reason, COUNT(*) as count FROM failures GROUP BY reason")
    rejection_reasons = {row['reason']: row['count'] for row in cursor.fetchall()}


    # Calculate hash of inputs
    cursor.execute("SELECT sha256 FROM files ORDER BY sha256")
    file_hashes = [row['sha256'] for row in cursor.fetchall()]
    combined_hashes = "".join(file_hashes)
    hash_of_inputs = hashlib.sha256(combined_hashes.encode('utf-8')).hexdigest()

    manifest_data = {
        "dataset_version": config.get('dataset', {}).get('version', '1.0'),
        "created_at": datetime.now().isoformat(),
        "counts": {
            "kept": kept_count,
            "rejected": rejected_count,
        },
        "provider_stats": provider_stats,
        "rejection_reasons": rejection_reasons,
        "hash_of_inputs": hash_of_inputs
    }

    with open(manifest_file, 'w') as f:
        json.dump(manifest_data, f, indent=4)
