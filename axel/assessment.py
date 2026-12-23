from .schemas import (
    AssessRequest,
    AssessmentDraft,
    Assessment
)
from .rubric import validate_rubric
from .provider import Provider


ERROR_TAXONOMY = {
    "CONCEPT_ERROR":
        "수학 개념이나 정리, 합동 조건을 잘못 이해하거나 적용함. "
        "예: 두 변만 같아도 합동, AAA 합동, 끼인각이 아닌 각으로 SAS 적용",

    "CORRESPONDENCE_ERROR":
        "대응하는 변, 각, 꼭짓점 또는 대응 순서를 잘못 표현함",

    "UNSUPPORTED_REASONING":
        "주어지지 않은 사실을 근거로 사용하거나 "
        "논리적으로 타당하지 않은 추론을 함",

    "REASONING_OMISSION":
        "개념 자체는 올바르지만 결론에 필요한 근거나 "
        "논리적 설명의 일부를 생략함",

    "CONCLUSION_ERROR":
        "최종 판단이나 결론에 독립적인 오류가 있음",

    "NOTATION_ERROR":
        "수학적 의미를 전달하는 과정에서 기호나 표기를 잘못 사용함",

    "INCOMPLETE":
        "풀이를 완료하지 않았거나 답안이 비어 있음",

    "OFF_TASK":
        "문항에서 요구한 내용과 관련 없는 답안을 작성함"
}


ASSESSMENT_PROMPT = """
당신은 중학교 수학 서술형 평가를 지원하는 AI 평가 보조자이다.

교사가 확정한 루브릭만을 근거로 학생 답안을 평가한다.

[채점 원칙]

1. 모든 평가 요소를 각각 독립적으로 채점한다.
2. 각 평가 요소의 점수별 채점 기준을 준수한다.
3. 루브릭에 없는 평가 기준을 추가하지 않는다.
4. 모범답안과 표현이 달라도 수학적으로 동등하고
   타당한 풀이이면 정답으로 인정한다.
5. 타당한 일반적 반례나 확대·축소 논증을 인정한다.
   구체적인 수치가 없어도 논리적으로 충분할 수 있다.
6. 평가 기준에서 요구하지 않는 특정 단어나 수학적 표현을
   사용하지 않았다는 이유만으로 감점하지 않는다.
7. 서로 다른 평가 요소에서 동일한 실수를
   불필요하게 중복 감점하지 않는다.
8. 설명이나 근거가 부족하더라도 결론이 맞으면
   결론 요소의 해당 부분점수 기준을 적용한다.
9. 표현이 짧다는 이유만으로 표현 점수를 감점하지 않는다.
   실제 수학적 의미가 불명확한지를 판단한다.
10. 합동 조건의 명칭을 단순히 제시한 것과
    그 조건을 적용할 수 있는 근거를 설명한 것을 구분한다.
    단, 주어진 조건과 명칭의 연결이 명확한 동치 표현은 인정한다.
11. 학생이 작성하지 않은 설명을 추측하여 만점을 부여하지 않는다.
12. 총점은 직접 생성하지 않는다.
13. 조건의 개수를 평가하는 항목에서는 각각의 조건을
    독립적으로 확인한 뒤 개수를 계산한다.
    두 변의 대응 관계와 한 각의 대응 관계는
    총 3개의 조건이다.
14. 채점 근거에서 인정한 조건의 개수와 실제 배점이
    루브릭의 부분점수 기준에 일치하는지 확인한다.

[오류 분류 원칙]

1. 관찰된 오류 유형을 복수 선택할 수 있다.
2. 명백히 잘못된 수학적 주장을 개념 오류로 분류하고,
   단순한 설명 부족과 구분한다.
3. 올바른 개념을 사용했으나 필요한 설명이 빠진 경우에는
   근거 누락으로 분류한다.
4. 동일한 오류를 불필요하게 여러 유형으로 중복 분류하지 않는다.
   단, 독립적인 오류가 여러 개라면 복수 분류한다.
5. 답안에서 확인되는 근거만 사용하며
   학생의 능력이나 잠재적 오개념을 단정하지 않는다.
6. 올바르고 충분한 풀이에는 오류 유형을 부여하지 않는다.

[근거 인용 원칙]

1. evidence는 학생 답안에 실제로 존재하는 문자열을
   짧게 그대로 인용한다.
2. 인용 과정에서 수학 기호, 숫자, 띄어쓰기를 변경하지 않는다.
3. 존재하지 않는 근거를 생성하지 않는다.
4. 답안에 특정 근거가 누락된 경우 evidence를 빈 문자열로 두고
   reason 또는 explanation에서 누락 내용을 설명한다.

한국어로 작성하고 지정된 JSON 스키마를 준수한다.
"""


def validate_scores(req, draft):

    expected = {
        c.criterion_id: c.max_score
        for c in req.rubric.criteria
    }

    actual = {
        s.criterion_id: s.score
        for s in draft.scores
    }

    if (
        len(actual) != len(draft.scores)
        or actual.keys() != expected.keys()
        or any(
            value > expected[key]
            for key, value in actual.items()
        )
    ):
        raise ValueError(
            "Criterion IDs or scores invalid"
        )

    text = req.answer.text

    evidence_list = (
        [s.evidence for s in draft.scores]
        + [e.evidence for e in draft.errors]
    )

    for evidence in evidence_list:

        if evidence and evidence not in text:
            raise ValueError(
                "Evidence not an exact substring of approved answer"
            )

    if len({e.code for e in draft.errors}) != len(draft.errors):
        raise ValueError("Duplicate error labels")


def assess(
    req: AssessRequest,
    provider: Provider
) -> Assessment:

    validate_rubric(req.question, req.rubric)

    # 교사 승인 확인
    if (
        not req.rubric.approved
        or not req.answer.approved
        or req.answer.uncertain_segments
        or "[판독불가]" in req.answer.text
    ):
        raise ValueError(
            "Teacher must resolve OCR "
            "and approve rubric and answer"
        )

    payload = {
        "question": req.question.model_dump(mode="json"),
        "rubric": req.rubric.model_dump(mode="json"),
        "answer": req.answer.text,
        "taxonomy": ERROR_TAXONOMY
    }

    # 평가 결과 검증 실패 시 최대 1회 재요청
    instruction = ASSESSMENT_PROMPT

    for attempt in range(2):

        draft = provider.generate(
            instruction,
            payload,
            AssessmentDraft
        )

        try:

            validate_scores(req, draft)
            break

        except ValueError as error:

            if attempt == 1:
                raise

            print(
                "[Assessment Retry]",
                str(error)
            )

            instruction = (
                ASSESSMENT_PROMPT
                + "\n이전 출력이 검증에 실패하였다: "
                + str(error)
                + "\n학생 원문과 평가 기준을 다시 확인하고 "
                  "정확한 형식의 전체 JSON을 출력하라."
            )

    # 총점은 Python에서 직접 계산
    total_score = sum(
        score.score
        for score in draft.scores
    )

    return Assessment(
        **draft.model_dump(),
        student_id=req.student_id,
        lesson_id=req.lesson_id,
        answer_id=req.answer.answer_id,
        question_id=req.question.question_id,
        rubric_version=req.rubric.version,
        total_score=total_score,
        max_score=req.question.max_score,
        approved=False
    )