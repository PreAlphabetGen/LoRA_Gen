from datasketch import MinHash, MinHashLSH

class Deduplicator:
    """
    A class to handle deduplication of text data using MinHash.
    """
    def __init__(self, threshold=0.9, num_perm=128, ngram_size=3):
        self.threshold = threshold
        self.num_perm = num_perm
        self.lsh = MinHashLSH(threshold=self.threshold, num_perm=self.num_perm)
        self.minhashes = {}

    def _get_ngrams(self, text: str) -> set:
        """
        Generates character n-grams from the text.
        """
        text = text.lower()
        return set(text[i:i+self.ngram_size] for i in range(len(text) - self.ngram_size + 1))

    def is_duplicate(self, text: str, item_id: str) -> bool:
        """
        Checks if the given text is a duplicate of any text seen before.
        """
        m = MinHash(num_perm=self.num_perm)
        for ngram in self._get_ngrams(text):
            m.update(ngram.encode('utf8'))

        # Query LSH for similar items
        result = self.lsh.query(m)
        
        # If result is not empty, it means we found similar items, so it's a duplicate
        if result:
            return True
        
        # If no similar items found, add the new item to the LSH
        # We only insert if it's not a duplicate of anything already seen
        self.lsh.insert(item_id, m)
        self.minhashes[item_id] = m # Store the MinHash object for the item_id
        return False
