from typing import Dict, Type
from pydantic import ValidationError
from .schemas import QuestionerOutput, WriterOutput, CriticOutput, RedTeamOutput
import re
from store.db import get_db_connection
import logging # Added

def is_obvious(question_text: str, chunk_text: str) -> bool:
    """
    Checks if a question is obvious based on heuristics from the spec.
    """
    q_lower = question_text.lower().strip()
    chunk_lower = chunk_text.lower().strip()

    if q_lower.startswith("what is") or q_lower.startswith("who is"):
        return True

    q_words = set(re.findall(r'\b\w+\b', q_lower))
    if not q_words:
        return False

    chunk_words = set(re.findall(r'\b\w+\b', chunk_lower))
    overlap_words = q_words.intersection(chunk_words)
    overlap_percentage = len(overlap_words) / len(q_words)

    if overlap_percentage > 0.7:
        return True

    return False

def validate_output(output: Dict, model: Type, chunk_text: str = None, chunk_id: int = None) -> bool:
    """
    Validates the output of a provider against a Pydantic model and other rules.
    """
    try:
        validated_model = model.model_validate(output)
    except ValidationError as e:
        logging.error(f"Schema validation error: {e}") # Changed print to logging.error
        return False

    if isinstance(validated_model, QuestionerOutput):
        if chunk_id is None:
            logging.warning("Warning: chunk_id not provided for QuestionerOutput validation. Cannot check min_questions.") # Changed print to logging.warning
            return False
        
        # NEW: Fetch min_questions from the database for the specific chunk
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT min_questions FROM chunks WHERE chunk_id = ?", (chunk_id,))
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            logging.error(f"Validation error: Could not find chunk with ID {chunk_id} to check min_questions.") # Changed print to logging.error
            return False
        
        min_questions = result['min_questions']
        if len(validated_model.questions) < min_questions:
            logging.error(f"Validation error: Generated only {len(validated_model.questions)} questions, but chunk {chunk_id} requires {min_questions}.") # Changed print to logging.error
            return False

        if chunk_text is None:
            return True
        for question in validated_model.questions:
            if is_obvious(question.q, chunk_text):
                logging.error(f"Validation error: Question is obvious - '{question.q}'") # Changed print to logging.error
                return False

    elif isinstance(validated_model, WriterOutput):
        if chunk_text is None:
            return True
        for start, end in validated_model.source_offsets:
            if not (0 <= start < end <= len(chunk_text)):
                logging.error(f"Validation error: Invalid source offset [{start}, {end}].") # Changed print to logging.error
                return False
    
    return True

def validate_questioner_output(output: Dict, chunk_text: str = None, chunk_id: int = None) -> bool:
    return validate_output(output, QuestionerOutput, chunk_text, chunk_id)

def validate_writer_output(output: Dict, chunk_text: str = None, chunk_id: int = None) -> bool:
    return validate_output(output, WriterOutput, chunk_text)

def validate_critic_output(output: Dict, chunk_text: str = None, chunk_id: int = None) -> bool:
    return validate_output(output, CriticOutput, chunk_text)

def validate_redteam_output(output: Dict, chunk_text: str = None, chunk_id: int = None) -> bool:
    return validate_output(output, RedTeamOutput, chunk_text)