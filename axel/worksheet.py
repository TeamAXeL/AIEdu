from typing import Literal

from pydantic import Field

from .schemas import Schema, Assessment, GroupRequest
from .provider import Provider
from .grouping import group
from .read_models import group_code


class WorksheetRequest(Schema):
    lesson_id: str
    group_code: str
    assessments: list[Assessment]
    history: list[Assessment] = Field(default_factory=list)
    teacher_note: str = Field(default="", max_length=500)


class ActivityStage(Schema):
    minutes: int
    activity: str
    teacher_guidance: str


class WorksheetPlanDraft(Schema):
    selection_reason: str
    teacher_prompts: list[str]
    stage_1_guidance: str
    stage_2_guidance: str
    stage_3_guidance: str
    observation_criteria: list[str]
    history_usage: str


class Worksheet(Schema):
    lesson_id: str
    group_code: str
    student_ids: list[str]
    student_count: int
    template_id: str
    title: str
    objective: str
    duration_minutes: Literal[10] = 10
    materials: list[str]
    instructions: list[str]
    diagram: dict[str, dict[str, list[int]]] | None = None
    stages: list[ActivityStage]
    teacher_prompts: list[str]
    selection_reason: str
    observation_criteria: list[str]
    history_usage: str
    creates_new_assessment_questions: Literal[False] = False
    approved: bool = False


TEMPLATES = {
    "A": {
        "template_id": "TPL_CONCEPT_01",
        "title": "합동 조건 비교하기",
        "objective": "삼각형의 합동 조건을 올바르게 구분한다.",
        "materials": ["기존 교과서", "이전 평가 답안"],
        "instructions": [
            "이전 답안에서 사용한 합동 조건을 확인하세요.",
            "교과서에 제시된 합동 조건과 비교하세요.",
            "주어진 변과 각을 표시하고 관계를 설명하세요."
        ],
        "stage_names": [
            "이전 풀이 확인",
            "합동 조건 비교",
            "조건과 근거 설명"
        ],
        "diagram": None
    },
    "B": {
        "template_id": "TPL_CORRESPONDENCE_01",
        "title": "겹쳐 보고 짝 찾기",
        "objective": "대응점, 대응변, 대응각을 정확히 찾는다.",
        "materials": ["삼각형 그림", "색연필", "투명 종이"],
        "instructions": [
            "왼쪽 삼각형을 투명 종이에 따라 그린 후 오른쪽 삼각형과 겹쳐 보세요.",
            "겹치는 꼭짓점끼리 같은 색으로 표시하세요.",
            "대응하는 꼭짓점의 순서를 기호로 나타내세요.",
            "대응점을 어떻게 찾았는지 문장으로 설명하세요."
        ],
        "stage_names": [
            "겹쳐 보기",
            "색으로 대응점 찾기",
            "기호와 문장으로 표현하기"
        ],
        "diagram": {
            "left": {
                "A": [65, 20],
                "B": [20, 120],
                "C": [165, 120]
            },
            "right": {
                "D": [120, 20],
                "E": [165, 120],
                "F": [20, 120]
            }
        }
    },
    "C": {
        "template_id": "TPL_REASONING_01",
        "title": "근거와 결론 연결하기",
        "objective": "수학적 풀이의 논리적 연결을 명확하게 표현한다.",
        "materials": ["이전 평가 답안", "교사 확정 모범 답안"],
        "instructions": [
            "자신의 이전 풀이를 읽어 보세요.",
            "주어진 조건과 결론에 밑줄을 그으세요.",
            "모범 답안과 비교하여 누락된 근거를 확인하세요.",
            "조건, 근거, 결론 순서로 이전 풀이를 고쳐 쓰세요."
        ],
        "stage_names": [
            "이전 풀이 읽기",
            "누락된 근거 확인",
            "논리적으로 다시 쓰기"
        ],
        "diagram": None
    },
    "D": {
        "template_id": "TPL_EXTENSION_01",
        "title": "나의 풀이 설명하고 비교하기",
        "objective": "수학적 의사소통과 풀이 설명 능력을 강화한다.",
        "materials": ["기존 완성 답안", "교사 확정 모범 답안"],
        "instructions": [
            "자신이 완성한 이전 풀이를 확인하세요.",
            "모범 답안과 설명 방식을 비교하세요.",
            "자신의 풀이가 수학적으로 타당한 이유를 설명하세요."
        ],
        "stage_names": [
            "풀이 확인",
            "설명 방식 비교",
            "풀이의 타당성 설명"
        ],
        "diagram": None
    },
    "E": {
        "template_id": "TPL_REVIEW_01",
        "title": "이전 풀이 돌아보고 수정하기",
        "objective": "불명확하거나 부족한 풀이 내용을 보완한다.",
        "materials": ["이전 평가 답안", "교사 피드백"],
        "instructions": [
            "이전 답안과 교사 피드백을 확인하세요.",
            "설명이 부족하거나 수정이 필요한 부분을 표시하세요.",
            "기존 풀이를 수정하고 교사와 함께 확인하세요."
        ],
        "stage_names": [
            "피드백 확인",
            "수정할 부분 찾기",
            "풀이 수정 및 설명"
        ],
        "diagram": None
    }
}

ERROR_TO_TEMPLATE = {
    "CONCEPT_ERROR": "A",
    "CORRESPONDENCE_ERROR": "B",
    "REASONING_OMISSION": "C",
    "UNSUPPORTED_REASONING": "C",
    "NO_OBSERVED_ERROR": "D",
    "CONCLUSION_ERROR": "E",
    "NOTATION_ERROR": "E",
    "INCOMPLETE": "E",
    "OFF_TASK": "E"
}


WORKSHEET_PROMPT = """
You are an AI assistant supporting a middle school mathematics teacher.

Create a teacher-facing instructional plan in Korean based on
the selected existing activity template and approved assessment summaries.

Rules:

1. Never generate a new assessment question or test item.
2. Do not modify the supplied activity template.
3. Explain why the selected activity addresses the observed errors.
4. Provide teacher guidance for the three existing activity stages.
5. Provide short classroom discussion prompts, not assessment questions.
6. Provide observable criteria for checking student improvement.
7. If previous assessment history exists, use it carefully.
8. If history is missing, explicitly state that.
9. Do not assume student ability, personality or learning improvement.
10. All results are drafts requiring teacher review.
"""


def summarize_assessment(a: Assessment) -> dict:
    return {
        "lesson_id": a.lesson_id,
        "score": a.total_score,
        "max_score": a.max_score,
        "errors": [
            {
                "code": e.code.value,
                "explanation": e.explanation
            }
            for e in a.errors
        ]
    }


def generate_worksheet(
    req: WorksheetRequest,
    provider: Provider
) -> Worksheet:

    records = [
        a for a in req.assessments
        if a.approved and a.lesson_id == req.lesson_id
    ]

    if not records:
        raise ValueError("No approved assessments for this lesson")

    if len({a.student_id for a in records}) != len(records):
        raise ValueError("One assessment per student is required")

    if req.group_code in TEMPLATES:

        members = [
            a for a in records
            if group_code(a) == req.group_code
        ]

        template_key = req.group_code

    else:

        result = group(
            GroupRequest(
                lesson_id=req.lesson_id,
                assessments=records
            )
        )

        selected = next(
            (
                g for g in result.groups
                if g.code == req.group_code
            ),
            None
        )

        if selected is None:
            raise ValueError("Unknown or empty learning group")

        members = [
            a for a in records
            if a.student_id in selected.student_ids
        ]

        template_key = ERROR_TO_TEMPLATE.get(req.group_code)

    if not members or template_key is None:
        raise ValueError("No matching students or activity template")

    template = TEMPLATES[template_key]

    member_ids = sorted({
        a.student_id for a in members
    })

    if any(
        not h.approved
        or h.student_id not in member_ids
        or h.lesson_id == req.lesson_id
        for h in req.history
    ):
        raise ValueError("Invalid or unapproved history records")

    payload = {
        "group_code": req.group_code,
        "student_count": len(member_ids),
        "template": template,
        "current_assessments": [
            summarize_assessment(a) for a in members
        ],
        "previous_assessments": [
            summarize_assessment(a) for a in req.history
        ],
        "teacher_note": req.teacher_note
    }

    draft = provider.generate(
        WORKSHEET_PROMPT,
        payload,
        WorksheetPlanDraft
    )

    guidance = [
        draft.stage_1_guidance,
        draft.stage_2_guidance,
        draft.stage_3_guidance
    ]

    minutes = [3, 3, 4]

    stages = [
        ActivityStage(
            minutes=minutes[i],
            activity=template["stage_names"][i],
            teacher_guidance=guidance[i]
        )
        for i in range(3)
    ]

    return Worksheet(
        lesson_id=req.lesson_id,
        group_code=req.group_code,
        student_ids=member_ids,
        student_count=len(member_ids),
        template_id=template["template_id"],
        title=template["title"],
        objective=template["objective"],
        materials=template["materials"],
        instructions=template["instructions"],
        diagram=template["diagram"],
        stages=stages,
        teacher_prompts=draft.teacher_prompts,
        selection_reason=draft.selection_reason,
        observation_criteria=draft.observation_criteria,
        history_usage=draft.history_usage,
        approved=False
    )
