from langdetect import detect, DetectorFactory
import os

# Set seed for reproducibility (optional, but good practice for langdetect)
# DetectorFactory.seed = 0 # Removed as it can cause issues in multi-threaded environments

def detect_language(text: str) -> str:
    """
    Detects the language of the given text using the langdetect-py library.
    Returns 'en' if detection fails or if the text is too short.
    """
    try:
        # langdetect works better with longer texts.
        # If text is very short, it might return 'unknown' or raise an exception.
        if len(text.strip()) < 10: # Heuristic: require at least 10 non-whitespace characters
            return 'en' # Default to English for very short texts

        return detect(text)
    except Exception:
        # Catch any exceptions during detection (e.g., no features in text)
        return 'en' # Default to English if detection fails
