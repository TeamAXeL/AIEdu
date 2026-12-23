from pydantic import Field

from .schemas import (
    Schema,
    Question,
    Rubric,
    Criterion,
    Level
)

from .provider import Provider, ProviderError


# LLM은 평가 요소와 점수별 설명만 생성
class CriterionProposal(Schema):

    label: str

    descriptions_by_score: list[str] = Field(
        min_length=2,
        max_length=101
    )


class RubricProposal(Schema):

    criteria: list[CriterionProposal] = Field(
        min_length=1
    )


RUBRIC_PROMPT = """
당신은 중학교 수학 서술형 평가를 지원하는 AI이다.

교사가 등록한 문항, 성취기준, 모범답안을 분석하여
평가 루브릭 초안을 추천한다.

[필수 규칙]

1. 새로운 평가 문항을 출제하지 않는다.
2. 교사가 지정한 총배점과 반드시 일치해야 한다.
3. 평가 요소는 개념 이해, 풀이 과정, 논리적 근거,
   답안 표현 등을 문항에 맞게 구성한다.
4. 평가 요소 사이에 중복 감점이 발생하지 않도록 한다.
5. 수학적으로 타당한 동치 풀이를 인정한다.
6. 각 평가 요소의 채점 기준은 0점부터 만점까지
   순서대로 하나씩 작성한다.
7. descriptions_by_score의 첫 번째 항목은 0점,
   두 번째 항목은 1점에 해당한다.
8. 평가 요소별 만점은 descriptions_by_score의
   항목 개수에서 1을 뺀 값이다.
9. 모든 평가 요소의 만점을 합하면
   교사가 입력한 max_score와 정확히 일치해야 한다.

[예시]

10점 만점 문항에서 평가 요소가 3개이고
각각 3점, 4점, 3점이라면,
descriptions_by_score 항목 수는 각각 4개, 5개, 4개이다.

이 예시를 그대로 복제하지 말고
입력된 문항의 특성에 맞게 구성한다.

채점 기준은 한국어로 구체적이고 관찰 가능하게 작성한다.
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

    instruction = RUBRIC_PROMPT

    for attempt in range(2):

        try:

            proposal = provider.generate(
                instruction,
                question.model_dump(mode="json"),
                RubricProposal
            )

            criteria = []

            for index, item in enumerate(
                proposal.criteria,
                start=1
            ):

                # 점수 번호와 최대 배점은 Python에서 계산
                levels = [
                    Level(
                        score=score,
                        description=description
                    )
                    for score, description in enumerate(
                        item.descriptions_by_score
                    )
                ]

                criterion = Criterion(
                    criterion_id=f"C{index}",
                    label=item.label,
                    max_score=len(levels) - 1,
                    levels=levels
                )

                criteria.append(criterion)

            rubric = Rubric(
                question_id=question.question_id,
                version=1,
                approved=False,
                criteria=criteria
            )

            validate_rubric(question, rubric)

            return rubric

        except ProviderError as e:

            # 형식 오류에 대해서만 재요청
            if (
                attempt == 1
                or "Schema validation failed" not in str(e)
            ):
                raise

        except ValueError as e:

            if attempt == 1:
                raise

        print("[Rubric Retry] Recommending rubric again.")

        instruction = (
            RUBRIC_PROMPT
            + "\n이전 출력이 평가 기준 검증에 실패했다."
            + f"\n전체 총배점은 반드시 "
              f"{question.max_score}점이어야 한다."
            + "\n각 요소의 점수별 기준 개수를 다시 확인한다."
        )