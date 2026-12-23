from .schemas import StudentFeedbackRequest, GroupFeedbackRequest, FeedbackDraft, Feedback, GroupRequest
from .grouping import group
from .provider import Provider

RULES="교사 검토용 피드백 초안만 작성. 확인된 풀이와 오류 근거에 제한. 현재 답안의 잘한 점, 보완할 점, 학생이 실행할 다음 단계, 교사의 지도 활동을 작성. 새 평가 문항을 출제하거나 학생 능력/성격을 단정하지 말 것. 이력이 없으면 없다고 명시. 한국어."
def summary(a):
    return {"lesson_id":a.lesson_id,"score":a.total_score,"max_score":a.max_score,"scores":[s.model_dump(mode="json") for s in a.scores],"errors":[e.model_dump(mode="json") for e in a.errors]}
def student_feedback(req: StudentFeedbackRequest, provider: Provider) -> Feedback:
    a=req.current
    if not a.approved or any(not h.approved or h.student_id!=a.student_id or h.lesson_id==a.lesson_id for h in req.history):
        raise ValueError("Only approved current/previous same-student records")
    d=provider.generate(RULES,{"current":summary(a),"history":[summary(h) for h in req.history],"teacher_note":req.teacher_note},FeedbackDraft)
    return Feedback(**d.model_dump(),target_id=a.student_id,approved=False)

def group_feedback(req: GroupFeedbackRequest, provider: Provider) -> Feedback:
    if req.group_code=="NEEDS_TEACHER_REVIEW": raise ValueError("Teacher review required")
    result=group(GroupRequest(lesson_id=req.lesson_id,assessments=req.assessments))
    from .read_models import GROUPS, group_code
    if req.group_code in GROUPS:
        # The wireframe's exclusive display groups A–E use the same mapping as lesson view.
        if len({a.student_id for a in req.assessments})!=len(req.assessments):
            raise ValueError("Display-group feedback expects one answer per student per lesson")
        members=[a.student_id for a in req.assessments if group_code(a)==req.group_code]
    else:
        members=next((g.student_ids for g in result.groups if g.code==req.group_code),None)
    if not members: raise ValueError("Unknown or empty group")
    records=[summary(a) for a in req.assessments if a.student_id in members]
    d=provider.generate(RULES+" 동일 오류 학습군의 공통 어려움과 수업 중 실행할 지도 전략을 제안. 해당 군에 없는 오류를 일반화하지 말라.",{"group_code":req.group_code,"student_count":len(members),"records":records},FeedbackDraft)
    return Feedback(**d.model_dump(),target_id=req.group_code,approved=False)
