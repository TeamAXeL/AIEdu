import json
import unittest

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from axel.api import app
from axel.schemas import Question, Rubric, Assessment

from axel.item_spec import (
    ItemSpecRequest,
    generate_item_spec
)

from axel.worksheet import (
    WorksheetRequest,
    generate_worksheet
)


DATA = Path(__file__).resolve().parents[1] / "data"


def read_json(name):
    return json.loads(
        (DATA / name).read_text(encoding="utf-8")
    )


QUESTION = Question.model_validate(
    read_json("questions.json")[0]
)

RUBRIC = Rubric.model_validate(
    read_json("rubrics.json")[0]
)


class FakeProvider:

    def generate(
        self,
        instruction,
        payload,
        schema,
        image=None
    ):

        if schema.__name__ == "ItemSpecDraft":

            return schema.model_validate({
                "content_area": "Geometry",
                "estimated_difficulty": "medium",
                "difficulty_reason": "Requires reasoning",
                "evaluation_purpose": "Assess mathematical understanding",
                "criterion_metadata": [
                    {
                        "criterion_id": c["criterion_id"],
                        "accepted_expressions": [
                            "Equivalent reasoning"
                        ],
                        "anticipated_errors": [
                            "Missing justification"
                        ]
                    }
                    for c in payload["rubric"]["criteria"]
                ]
            })

        if schema.__name__ == "WorksheetPlanDraft":

            return schema.model_validate({
                "selection_reason": "Addresses correspondence errors",
                "teacher_prompts": [
                    "Explain the corresponding vertices"
                ],
                "stage_1_guidance": "Review the diagrams",
                "stage_2_guidance": "Mark matching vertices",
                "stage_3_guidance": "Explain the relationship",
                "observation_criteria": [
                    "Correct vertex correspondence"
                ],
                "history_usage": "No previous history"
            })

        raise AssertionError(
            f"Unexpected schema: {schema.__name__}"
        )


def make_assessment(
    student_id="S001",
    lesson_id="L1",
    approved=True
):

    return Assessment.model_validate({
        "student_id": student_id,
        "lesson_id": lesson_id,
        "answer_id": "TEST_" + student_id,
        "question_id": QUESTION.question_id,
        "rubric_version": 1,
        "scores": [
            {
                "criterion_id": "C1",
                "score": 1,
                "evidence": "ABC",
                "reason": "Partial understanding"
            }
        ],
        "errors": [
            {
                "code": "CORRESPONDENCE_ERROR",
                "evidence": "ABC",
                "explanation": "Incorrect vertex correspondence"
            }
        ],
        "review_notes": [],
        "total_score": 1,
        "max_score": 10,
        "approved": approved
    })


class ExtensionTests(unittest.TestCase):

    def setUp(self):
        self.provider = FakeProvider()

    def test_item_spec(self):

        request = ItemSpecRequest(
            question=QUESTION,
            rubric=RUBRIC
        )

        result = generate_item_spec(
            request,
            self.provider
        )

        self.assertEqual(
            result.question_id,
            QUESTION.question_id
        )

        self.assertEqual(
            result.standard_code,
            QUESTION.standard_code
        )

        self.assertEqual(
            sum(c.max_score for c in result.criteria),
            QUESTION.max_score
        )

        self.assertEqual(result.rubric, RUBRIC)
        self.assertFalse(result.approved)

    def test_worksheet(self):

        request = WorksheetRequest(
            lesson_id="L1",
            group_code="CORRESPONDENCE_ERROR",
            assessments=[
                make_assessment("S001"),
                make_assessment("S002"),
                make_assessment("S003", approved=False)
            ]
        )

        result = generate_worksheet(
            request,
            self.provider
        )

        self.assertEqual(result.student_count, 2)

        self.assertEqual(
            result.student_ids,
            ["S001", "S002"]
        )

        self.assertEqual(
            sum(s.minutes for s in result.stages),
            10
        )

        self.assertEqual(
            result.template_id,
            "TPL_CORRESPONDENCE_01"
        )

        self.assertIsNotNone(result.diagram)
        self.assertFalse(result.approved)
        self.assertFalse(
            result.creates_new_assessment_questions
        )

    def test_unapproved_assessment(self):

        request = WorksheetRequest(
            lesson_id="L1",
            group_code="CORRESPONDENCE_ERROR",
            assessments=[
                make_assessment(approved=False)
            ]
        )

        with self.assertRaises(ValueError):

            generate_worksheet(
                request,
                self.provider
            )

    def test_invalid_history(self):

        request = WorksheetRequest(
            lesson_id="L1",
            group_code="CORRESPONDENCE_ERROR",
            assessments=[
                make_assessment("S001")
            ],
            history=[
                make_assessment(
                    "S999",
                    lesson_id="L0"
                )
            ]
        )

        with self.assertRaises(ValueError):

            generate_worksheet(
                request,
                self.provider
            )

    def test_item_spec_api(self):

        request = ItemSpecRequest(
            question=QUESTION,
            rubric=RUBRIC
        )

        with patch(
            "axel.api.provider",
            return_value=self.provider
        ):

            response = TestClient(app).post(
                "/ai/item-spec",
                json=request.model_dump(mode="json")
            )

        self.assertEqual(
            response.status_code,
            200,
            response.text
        )

        self.assertFalse(response.json()["approved"])

    def test_worksheet_api(self):

        request = WorksheetRequest(
            lesson_id="L1",
            group_code="CORRESPONDENCE_ERROR",
            assessments=[make_assessment()]
        )

        with patch(
            "axel.api.provider",
            return_value=self.provider
        ):

            response = TestClient(app).post(
                "/ai/worksheet",
                json=request.model_dump(mode="json")
            )

        self.assertEqual(
            response.status_code,
            200,
            response.text
        )

        self.assertEqual(
            response.json()["duration_minutes"],
            10
        )


if __name__ == "__main__":
    unittest.main()
