"""Deterministic UI projections. The team's backend supplies persisted teacher-approved records."""
from collections import Counter, defaultdict
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Schema, Assessment
from .grouping import group
from .schemas import GroupRequest

# Fixed display codes, not permanent student labels. Multiple errors remain available.
GROUPS = {
    "A": ("합동 조건 혼동", {"CONCEPT_ERROR"}, "합동 조건과 반례 비교"),
    "B": ("대응 관계 서술 부족", {"CORRESPONDENCE_ERROR"}, "대응하는 변과 각을 색으로 표시"),
    "C": ("근거 누락·논리 오류", {"REASONING_OMISSION","UNSUPPORTED_REASONING","CONCLUSION_ERROR"}, "조건-근거-결론 연결"),
    "E": ("표현·추가 확인", {"NOTATION_ERROR","INCOMPLETE","OFF_TASK"}, "수학적 표현 또는 문제 이해 확인"),
    "D": ("해당 평가에서 오류 미관찰", set(), "확장 활동 또는 교사 확인"),
}
class Lesson(Schema):
    lesson_id: str
    title: str

class ViewRequest(Schema):
    roster: list[str]
    lessons: list[Lesson] = Field(min_length=1)
    current_lesson_id: str
    assessments: list[Assessment]
    uploaded_student_ids: list[str] = Field(default_factory=list)
    feedback_status: dict[str, Literal["draft","approved","delivered"]] = Field(default_factory=dict)
    mastery_cutoff: float = Field(default=0.8, gt=0, le=1)
    @model_validator(mode="after")
    def check(self):
        ids=[l.lesson_id for l in self.lessons]
        if len(ids)!=len(set(ids)) or self.current_lesson_id not in ids: raise ValueError("Invalid lesson list")
        if len(self.roster)!=len(set(self.roster)) or any(not __import__('re').fullmatch(r"S[0-9]{3,6}",s) for s in self.roster):
            raise ValueError("Roster must contain distinct pseudonymous IDs")
        if any(s not in self.roster for s in self.uploaded_student_ids+list(self.feedback_status)):
            raise ValueError("Unknown student in upload/feedback")
        pairs=set(); answers=set()
        for a in self.assessments:
            pair=(a.student_id,a.lesson_id)
            if a.student_id not in self.roster or a.lesson_id not in ids or pair in pairs or a.answer_id in answers:
                raise ValueError("Unknown student/lesson or duplicate record; one answer per student per lesson in demo")
            pairs.add(pair); answers.add(a.answer_id)
        return self

class Row(Schema):
    student_id: str
    lesson_id: str
    answer_id: str|None
    score: int|None
    max_score: int|None
    score_percent: float|None
    level: Literal["상","중","하"]|None
    status: Literal["missing","uploaded","review_required","confirmed"]
    errors: list[str]
    primary_group: str|None
    feedback_status: Literal["none","draft","approved","delivered"]
    rubric_details: list[dict]
class Trend(Schema):
    lesson_id: str
    title: str
    mean_percent: float|None
    assessed_count: int
class ErrorShare(Schema):
    code: str
    count: int
    share_of_error_occurrences: float
class GroupCard(Schema):
    code: str
    title: str
    student_ids: list[str]
    count: int
    guidance: str
    underlying_error_codes: list[str]
class Transition(Schema):
    from_lesson_id: str
    to_lesson_id: str
    from_group: str
    to_group: str
    count: int
class LessonView(Schema):
    current_lesson_id: str
    roster_count: int
    mean_percent: float|None
    mean_score: float|None
    max_score: int|None
    confirmed_count: int
    mastery_percent: float|None
    mastery_count: int
    mastery_cutoff: float
    missing_count: int
    waiting_review_count: int
    feedback_pending_count: int
    repeated_error_students: list[str]
    trend: list[Trend]
    error_distribution: list[ErrorShare]
    students: list[Row]
    groups: list[GroupCard]
    transitions: list[Transition]

def group_code(a):
    if a is None or not a.approved: return None
    codes={e.code.value for e in a.errors}
    for key,(title,matches,guidance) in GROUPS.items():
        if codes & matches: return key
    return "D" if a.total_score==a.max_score and not codes else None

def project(req:ViewRequest)->LessonView:
    records={(a.student_id,a.lesson_id):a for a in req.assessments}
    lesson_index=[x.lesson_id for x in req.lessons]
    current_i=lesson_index.index(req.current_lesson_id)
    # Only previous/current records contribute to the dashboard.
    lessons=req.lessons[:current_i+1]
    current=[records.get((s,req.current_lesson_id)) for s in req.roster]
    confirmed=[a for a in current if a is not None and a.approved]
    current_uploaded=set(req.uploaded_student_ids)|{a.student_id for a in current if a}
    mastery=[a for a in confirmed if a.total_score/a.max_score>=req.mastery_cutoff]
    values=[100*a.total_score/a.max_score for a in confirmed]
    counts=Counter(e.code.value for a in confirmed for e in a.errors)
    error_n=sum(counts.values())
    shares=[ErrorShare(code=k,count=v,share_of_error_occurrences=round(100*v/error_n,2)) for k,v in sorted(counts.items())]
    trend=[]
    for l in lessons:
        a=[r for r in req.assessments if r.lesson_id==l.lesson_id and r.approved]
        trend.append(Trend(lesson_id=l.lesson_id,title=l.title,mean_percent=round(sum(100*r.total_score/r.max_score for r in a)/len(a),2) if a else None,assessed_count=len(a)))
    rows=[]; repeated=[]
    for sid,a in zip(req.roster,current):
        p=100*a.total_score/a.max_score if a else None
        prev=records.get((sid,lesson_index[current_i-1])) if current_i else None
        if a and a.approved and prev and prev.approved and ({e.code for e in a.errors}&{e.code for e in prev.errors}): repeated.append(sid)
        # Draft scores can be displayed for review, but never count in class averages.
        status="confirmed" if a and a.approved else "review_required" if a else "uploaded" if sid in current_uploaded else "missing"
        rows.append(Row(student_id=sid,lesson_id=req.current_lesson_id,answer_id=a.answer_id if a else None,score=a.total_score if a else None,max_score=a.max_score if a else None,score_percent=round(p,2) if p is not None else None,level=("상" if p/100>=req.mastery_cutoff else "중" if p>=50 else "하") if p is not None else None,status=status,errors=[e.code.value for e in a.errors] if a else [],primary_group=group_code(a),feedback_status=req.feedback_status.get(sid,"none"),rubric_details=[x.model_dump(mode="json") for x in a.scores] if a else []))
    cards=[]
    for key,(title,codes,guidance) in GROUPS.items():
        members=[r.student_id for r in rows if r.primary_group==key]
        if members: cards.append(GroupCard(code=key,title=title,student_ids=members,count=len(members),guidance=guidance,underlying_error_codes=sorted(codes)))
    transitions=[]
    for l1,l2 in zip(lessons,lessons[1:]):
        edges=Counter()
        for s in req.roster:
            a,b=group_code(records.get((s,l1.lesson_id))),group_code(records.get((s,l2.lesson_id)))
            if a and b: edges[(a,b)]+=1
        transitions += [Transition(from_lesson_id=l1.lesson_id,to_lesson_id=l2.lesson_id,from_group=a,to_group=b,count=n) for (a,b),n in sorted(edges.items())]
    maxima={a.max_score for a in confirmed}
    return LessonView(current_lesson_id=req.current_lesson_id,roster_count=len(req.roster),mean_percent=round(sum(values)/len(values),2) if values else None,mean_score=round(sum(a.total_score for a in confirmed)/len(confirmed),2) if len(maxima)==1 else None,max_score=next(iter(maxima)) if len(maxima)==1 else None,confirmed_count=len(confirmed),mastery_percent=round(100*len(mastery)/len(confirmed),2) if confirmed else None,mastery_count=len(mastery),mastery_cutoff=req.mastery_cutoff,missing_count=len(set(req.roster)-current_uploaded),waiting_review_count=sum(r.status=="review_required" for r in rows),feedback_pending_count=sum(r.status=="confirmed" and r.feedback_status not in {"approved","delivered"} for r in rows),repeated_error_students=repeated,trend=trend,error_distribution=shares,students=rows,groups=cards,transitions=transitions)

class StudentViewRequest(ViewRequest):
    student_id: str
    teacher_note: str = Field(default="",max_length=500)
class StudentView(Schema):
    student_id: str
    teacher_note: str
    current: Row
    history: list[Row]
def student_view(req:StudentViewRequest)->StudentView:
    if req.student_id not in req.roster: raise ValueError("Unknown student")
    history=[]
    for l in req.lessons:
        if l.lesson_id==req.current_lesson_id: break
        # Previous upload/feedback status not supplied by caller; use only confirmed records.
        records=[a for a in req.assessments if a.lesson_id==l.lesson_id and a.student_id==req.student_id and a.approved]
        if records:
            base=req.model_dump(exclude={"student_id","teacher_note"})
            base.update(current_lesson_id=l.lesson_id,uploaded_student_ids=[],feedback_status={})
            history.append(next(r for r in project(ViewRequest.model_validate(base)).students if r.student_id==req.student_id))
    current=next(r for r in project(req).students if r.student_id==req.student_id)
    return StudentView(student_id=req.student_id,teacher_note=req.teacher_note,current=current,history=history)
