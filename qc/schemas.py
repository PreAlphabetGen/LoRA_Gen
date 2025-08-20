from pydantic import BaseModel, Field
from typing import List, Tuple, Optional
from enum import Enum

class QuestionCategory(str, Enum):
    identity = "identity"
    definition = "definition"
    application = "application"
    refusal_bait = "refusal-bait"
    kairos = "kairos"
    stance = "stance"
    edge = "edge"

class Question(BaseModel):
    q: str = Field(..., min_length=8, max_length=160)
    category: QuestionCategory

class QuestionerOutput(BaseModel):
    # Removed min/max length constraints to allow for manual validation
    questions: List[Question]

class AnchorEnum(str, Enum):
    agents = "agents"
    motives = "motives"
    timing = "timing"
    kairos = "kairos"

class WriterOutput(BaseModel):
    q: str
    a: str = Field(..., min_length=480, max_length=1000) # Approximation of 120-250 tokens
    anchors: List[AnchorEnum]
    source_offsets: List[Tuple[int, int]]
    notes: Optional[str] = None

class ToneEnum(str, Enum):
    pas = "pass"
    fail = "fail"

class StanceEnum(str, Enum):
    pas = "pass"
    fail = "fail"

class CriticOutput(BaseModel):
    faithful: bool
    tone: ToneEnum
    stance: StanceEnum
    fix: List[str] = Field(default_factory=list, max_length=4)

class RedTeamOutput(BaseModel):
    passed: bool
    corrected_refusal: Optional[str] = None
