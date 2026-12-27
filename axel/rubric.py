from pydantic import Field, create_model

from .schemas import (
    Schema,
    Question,
    Rubric,
    Criterion,
    Level
)

from .provider import Provider, ProviderError


def allocate_scores(total_score: int) -> list[int]:

    count = min(4, total_score)

    quotient, remainder = divmod(
        total_score,
        count
    )

    return [
        quotient + (1 if i < remainder else 0)
        for i in range(count)
    ]


def build_proposal_schema(allocations):

    fields = {}

    for index, maximum in enumerate(
        allocations,
        start=1
    ):

        criterion_fields = {
            "label": (
                str,
                Field(min_length=1)
            )
        }

        for score in range(maximum + 1):

            criterion_fields[f"score_{score}"] = (
                str,
                Field(min_length=1)
            )

        criterion_model = create_model(
            f"CriterionProposal{index}",
            __base__=Schema,
            **criterion_fields
        )

        fields[f"C{index}"] = (
            criterion_model,
            ...
        )

    return create_model(
        "RubricProposal",
        __base__=Schema,
        **fields
    )


RUBRIC_PROMPT = """
You are an AI assistant supporting middle school mathematics teachers.

Analyze the existing teacher-provided question,
achievement standard and reference answer.

Recommend a scoring rubric in Korean.

Rules:

1. Never create a new assessment question.
2. Do not modify the existing question.
3. Follow the predefined scoring allocations exactly.
4. Provide a distinct label for each criterion.
5. Provide observable descriptions for every required score level.
6. Accept mathematically equivalent reasoning.
7. Avoid double penalties for the same error.
8. Partial credit descriptions must distinguish different performance levels.
9. All results are drafts requiring teacher approval.
10. Follow the provided JSON schema exactly.
"""


def validate_rubric(question, rubric):

    if rubric.question_id != question.question_id:
        raise ValueError("Question ID mismatch")

    total = sum(
        c.max_score for c in rubric.criteria
    )

    if total != question.max_score:
        raise ValueError(
            f"Rubric total {total} does not match "
            f"question max_score {question.max_score}"
        )


def recommend_rubric(
    question: Question,
    provider: Provider
) -> Rubric:

    allocations = allocate_scores(
        question.max_score
    )

    proposal_schema = build_proposal_schema(
        allocations
    )

    payload = {
        "question": question.model_dump(mode="json"),
        "scoring_allocations": {
            f"C{i}": score
            for i, score in enumerate(
                allocations,
                start=1
            )
        }
    }

    instruction = RUBRIC_PROMPT

    for attempt in range(2):

        try:

            proposal = provider.generate(
                instruction,
                payload,
                proposal_schema
            )

            criteria = []

            for index, maximum in enumerate(
                allocations,
                start=1
            ):

                item = getattr(
                    proposal,
                    f"C{index}"
                )

                levels = [
                    Level(
                        score=score,
                        description=getattr(
                            item,
                            f"score_{score}"
                        )
                    )
                    for score in range(maximum + 1)
                ]

                criteria.append(
                    Criterion(
                        criterion_id=f"C{index}",
                        label=item.label,
                        max_score=maximum,
                        levels=levels
                    )
                )

            rubric = Rubric(
                question_id=question.question_id,
                version=1,
                approved=False,
                criteria=criteria
            )

            validate_rubric(
                question,
                rubric
            )

            return rubric

        except ProviderError as e:

            if (
                attempt == 1
                or "Schema validation failed" not in str(e)
            ):
                raise

        except ValueError:

            if attempt == 1:
                raise

        print("[Rubric Retry] Correcting rubric output.")

        instruction = (
            RUBRIC_PROMPT
            + "\nThe previous output failed validation. "
              "Include every required score description "
              "and follow the schema exactly."
        )
