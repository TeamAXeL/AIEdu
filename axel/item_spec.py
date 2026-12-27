from typing import Literal

from pydantic import Field

from .schemas import Schema, Question, Rubric
from .provider import Provider, ProviderError
from .rubric import recommend_rubric, validate_rubric


class ItemSpecRequest(Schema):
    question: Question
    rubric: Rubric | None = None


class CriterionMetadata(Schema):
    criterion_id: str
    accepted_expressions: list[str]
    anticipated_errors: list[str]


class ItemSpecDraft(Schema):
    content_area: str
    estimated_difficulty: Literal["low", "medium", "high"]
    difficulty_reason: str
    evaluation_purpose: str
    criterion_metadata: list[CriterionMetadata]


class ItemSpecCriterion(Schema):
    criterion_id: str
    label: str
    max_score: int
    partial_credit: list[dict]
    accepted_expressions: list[str]
    anticipated_errors: list[str]


class ItemSpec(Schema):
    question_id: str
    standard_code: str
    standard_text: str
    content_area: str
    evaluation_elements: list[str]
    evaluation_purpose: str
    max_score: int
    estimated_difficulty: Literal["low", "medium", "high"]
    difficulty_reason: str
    difficulty_is_estimate: bool = True
    errors_are_anticipated: bool = True
    criteria: list[ItemSpecCriterion]
    rubric: Rubric
    approved: bool = False


ITEM_SPEC_PROMPT = """
You are an AI assistant supporting middle school mathematics teachers.

Analyze ONLY the teacher-provided question, reference answer,
achievement standard, and rubric.

Return the item specification metadata in Korean.

Rules:

1. Never create a new assessment question.
2. Do not change the question, reference answer, or rubric.
3. Identify the mathematical content area.
4. Explain the educational evaluation purpose.
5. Estimate difficulty as low, medium, or high.
6. Difficulty must be an estimate, not an observed statistic.
7. For each rubric criterion, provide mathematically equivalent
   acceptable answer expressions or reasoning approaches.
8. Provide plausible anticipated student errors.
9. Never claim that anticipated errors are empirically frequent.
10. Return exactly one metadata entry for each criterion_id.
11. Preserve every criterion_id exactly.
12. All explanations must be suitable for teacher review.
"""


def generate_item_spec(
    req: ItemSpecRequest,
    provider: Provider
) -> ItemSpec:

    question = req.question

    if req.rubric is None:
        rubric = recommend_rubric(question, provider)
    else:
        rubric = req.rubric

    validate_rubric(question, rubric)

    payload = {
        "question": question.model_dump(mode="json"),
        "rubric": rubric.model_dump(mode="json")
    }

    expected_ids = {
        c.criterion_id
        for c in rubric.criteria
    }

    instruction = ITEM_SPEC_PROMPT

    for attempt in range(2):

        try:
            draft = provider.generate(
                instruction,
                payload,
                ItemSpecDraft
            )

            actual_ids = [
                c.criterion_id
                for c in draft.criterion_metadata
            ]

            if (
                set(actual_ids) != expected_ids
                or len(actual_ids) != len(expected_ids)
            ):
                raise ValueError(
                    "Criterion metadata IDs do not match rubric"
                )

            break

        except ProviderError as e:
            if (
                attempt == 1
                or "Schema validation failed" not in str(e)
            ):
                raise

        except ValueError:
            if attempt == 1:
                raise

        print("[ItemSpec Retry] Correcting metadata.")

        instruction = (
            ITEM_SPEC_PROMPT
            + "\nReturn metadata for exactly these criterion IDs: "
            + ", ".join(sorted(expected_ids))
        )

    metadata = {
        item.criterion_id: item
        for item in draft.criterion_metadata
    }

    criteria = []

    for c in rubric.criteria:

        extra = metadata[c.criterion_id]

        criteria.append(
            ItemSpecCriterion(
                criterion_id=c.criterion_id,
                label=c.label,
                max_score=c.max_score,
                partial_credit=[
                    level.model_dump(mode="json")
                    for level in c.levels
                ],
                accepted_expressions=extra.accepted_expressions,
                anticipated_errors=extra.anticipated_errors
            )
        )

    return ItemSpec(
        question_id=question.question_id,
        standard_code=question.standard_code,
        standard_text=question.standard_text,
        content_area=draft.content_area,
        evaluation_elements=[
            c.label for c in rubric.criteria
        ],
        evaluation_purpose=draft.evaluation_purpose,
        max_score=question.max_score,
        estimated_difficulty=draft.estimated_difficulty,
        difficulty_reason=draft.difficulty_reason,
        criteria=criteria,
        rubric=rubric,
        approved=False
    )
