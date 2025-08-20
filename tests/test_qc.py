import unittest
from pydantic import ValidationError
from qc.schemas import QuestionerOutput, WriterOutput, CriticOutput, RedTeamOutput, Question, QuestionCategory, AnchorEnum, ToneEnum, StanceEnum
from qc.validate import validate_output, validate_questioner_output, validate_writer_output, validate_critic_output, validate_redteam_output
from qc.dedup import Deduplicator

class TestQC(unittest.TestCase):

    # Tests for qc/schemas.py
    def test_questioner_output_schema_valid(self):
        data = {"questions": [{"q": f"Question {i} is here.", "category": "identity"} for i in range(8)]}
        output = QuestionerOutput(questions=[Question(q=f"Question {i} is here.", category=QuestionCategory.identity) for i in range(8)])
        self.assertEqual(QuestionerOutput.parse_obj(data), output)

    def test_questioner_output_schema_invalid(self):
        data = {"questions": [{"q": "Short", "category": "invalid"}]} # q too short, invalid category
        with self.assertRaises(ValidationError):
            QuestionerOutput.parse_obj(data)

    def test_writer_output_schema_valid(self):
        data = {
            "q": "Question",
            "a": "Answer",
            "anchors": ["agents"],
            "source_offsets": [[0, 10]],
            "notes": "Some notes"
        }
        output = WriterOutput(
            q="Question",
            a="Answer",
            anchors=[AnchorEnum.agents],
            source_offsets=[(0, 10)],
            notes="Some notes"
        )
        self.assertEqual(WriterOutput.parse_obj(data), output)

    def test_critic_output_schema_valid(self):
        data = {
            "faithful": True,
            "tone": "pass",
            "stance": "pass",
            "fix": ["fix 1", "fix 2"]
        }
        output = CriticOutput(
            faithful=True,
            tone=ToneEnum.pas,
            stance=StanceEnum.pas,
            fix=["fix 1", "fix 2"]
        )
        self.assertEqual(CriticOutput.parse_obj(data), output)

    def test_redteam_output_schema_valid(self):
        data = {
            "passed": True,
            "corrected_refusal": "Refusal"
        }
        output = RedTeamOutput(
            passed=True,
            corrected_refusal="Refusal"
        )
        self.assertEqual(RedTeamOutput.parse_obj(data), output)

    # Tests for qc/validate.py
    def test_validate_output_valid(self):
        data = {"questions": [{"q": f"Question {i} is here.", "category": "identity"} for i in range(8)]}
        self.assertTrue(validate_questioner_output(data))

    def test_validate_output_invalid(self):
        data = {"questions": [{"q": "Short", "category": "invalid"}]}
        self.assertFalse(validate_questioner_output(data))

    # Tests for qc/dedup.py
    def test_deduplicator_no_duplicate(self):
        deduplicator = Deduplicator(threshold=0.9)
        self.assertFalse(deduplicator.is_duplicate("text 1", "id1"))
        self.assertFalse(deduplicator.is_duplicate("text 2", "id2"))

    def test_deduplicator_exact_duplicate(self):
        deduplicator = Deduplicator(threshold=0.9)
        deduplicator.is_duplicate("text 1", "id1")
        self.assertTrue(deduplicator.is_duplicate("text 1", "id1")) # Same ID, same text
        self.assertTrue(deduplicator.is_duplicate("text 1", "id2")) # Different ID, same text

    def test_deduplicator_similar_duplicate(self):
        deduplicator = Deduplicator(threshold=0.5) # Lower threshold for similarity
        deduplicator.is_duplicate("This is a test sentence.", "id1")
        self.assertTrue(deduplicator.is_duplicate("This is a test sentence.", "id2"))

if __name__ == '__main__':
    unittest.main()
