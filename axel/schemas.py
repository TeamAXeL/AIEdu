from enum import Enum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class ErrorCode(str, Enum):
    CONCEPT = "CONCEPT_ERROR"
    CORRESPONDENCE = "CORRESPONDENCE_ERROR"
    UNSUPPORTED = "UNSUPPORTED_REASONING"
    OMISSION = "REASONING_OMISSION"
    CONCLUSION = "CONCLUSION_ERROR"
    NOTATION = "NOTATION_ERROR"
    INCOMPLETE = "INCOMPLETE"
    OFF_TASK = "OFF_TASK"

class Question(Schema):
    question_id: str
    standard_code: str
    standard_text: str
    prompt: str = Field(min_length=1)
    reference_answer: str = Field(min_length=1)
    source: str = Field(min_length=1)
    max_score: int = Field(gt=0, le=100)

class Level(Schema):
    score: int = Field(ge=0)
    description: str = Field(min_length=1)

class Criterion(Schema):
    criterion_id: str
    label: str
    max_score: int = Field(gt=0, le=100)
    levels: list[Level]
    @model_validator(mode="after")
    def check_levels(self):
        if sorted(x.score for x in self.levels) != list(range(self.max_score+1)):
            raise ValueError("Each integer score needs exactly one descriptor")
        return self

class RubricDraft(Schema):
    criteria: list[Criterion] = Field(min_length=1)
    @model_validator(mode="after")
    def unique(self):
        if len({x.criterion_id for x in self.criteria}) != len(self.criteria):
            raise ValueError("Duplicate criterion_id")
        return self

class Rubric(RubricDraft):
    question_id: str
    version: int = Field(ge=1)
    approved: bool = False

class RecognitionDraft(Schema):
    text: str
    uncertain_segments: list[str]
    diagram_notes: list[str]

class RecognitionRequest(Schema):
    answer_id: str
    image_base64: str = Field(min_length=1, max_length=10_000_000)
    mime_type: Literal["image/png","image/jpeg","image/webp"]
    synthetic_or_adult_demo: Literal[True]

class Recognition(RecognitionDraft):
    answer_id: str
    approved: bool = False

class CriterionScore(Schema):
    criterion_id: str
    score: int = Field(ge=0)
    evidence: str
    reason: str = Field(min_length=1)

class ErrorFinding(Schema):
    code: ErrorCode
    evidence: str
    explanation: str = Field(min_length=1)

class AssessmentDraft(Schema):
    scores: list[CriterionScore]
    errors: list[ErrorFinding]
    review_notes: list[str]

class AssessRequest(Schema):
    student_id: str = Field(pattern=r"^S[0-9]{3,6}$")
    lesson_id: str
    question: Question
    rubric: Rubric
    answer: Recognition

class Assessment(AssessmentDraft):
    student_id: str = Field(pattern=r"^S[0-9]{3,6}$")
    lesson_id: str
    answer_id: str
    question_id: str
    rubric_version: int
    total_score: int = Field(ge=0)
    max_score: int = Field(gt=0)
    approved: bool = False
    @model_validator(mode="after")
    def check_total(self):
        if self.total_score != sum(x.score for x in self.scores) or self.total_score > self.max_score:
            raise ValueError("Invalid total score")
        return self

class Group(Schema):
    code: str
    student_ids: list[str]
    count: int

class GroupResult(Schema):
    lesson_id: str
    groups: list[Group]
    waiting_review: list[str]
    # Counts may overlap; no exclusive assignment.
    total_students: int

class GroupRequest(Schema):
    lesson_id: str
    assessments: list[Assessment]

class FeedbackDraft(Schema):
    strengths: list[str]
    diagnosis: list[str]
    student_feedback: str
    teacher_actions: list[str]
    history_usage: str

class Feedback(FeedbackDraft):
    target_id: str
    approved: bool = False

class StudentFeedbackRequest(Schema):
    current: Assessment
    history: list[Assessment] = Field(default_factory=list, max_length=20)
    teacher_note: str = Field(default="", max_length=500)

class GroupFeedbackRequest(Schema):
    lesson_id: str
    group_code: str
    assessments: list[Assessment]

class DocumentRecognitionRequest(Schema):
    answer_id: str
    pdf_base64: str = Field(min_length=1,max_length=10_000_000)
    page_number: int = Field(default=1,ge=1)
    synthetic_or_adult_demo: Literal[True]
