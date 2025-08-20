import os
import hashlib
from pathlib import Path

class ArtifactStore:
    """
    A class to handle storing and retrieving artifacts in a content-addressed manner.
    """
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def put(self, content: bytes) -> str:
        """
        Stores the given content and returns its sha256 hash.
        """
        sha256_hash = hashlib.sha256(content).hexdigest()
        artifact_path = self.base_path / sha256_hash
        
        if not artifact_path.exists():
            # Atomic write
            temp_path = self.base_path / f"temp_{sha256_hash}"
            with open(temp_path, 'wb') as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            os.rename(temp_path, artifact_path)
            
        return sha256_hash

    def get(self, sha256_hash: str) -> bytes:
        """
        Retrieves the content for the given sha256 hash.
        """
        artifact_path = self.base_path / sha256_hash
        if artifact_path.exists():
            with open(artifact_path, 'rb') as f:
                return f.read()
        return None
