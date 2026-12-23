from collections import defaultdict
from .schemas import GroupRequest, Group, GroupResult

def group(req: GroupRequest) -> GroupResult:
    by_student=defaultdict(list)
    seen=set()
    for a in req.assessments:
        if a.lesson_id!=req.lesson_id: raise ValueError("Mixed lessons")
        if a.answer_id in seen: raise ValueError("Duplicate answer_id")
        seen.add(a.answer_id)
        by_student[a.student_id].append(a)
    members=defaultdict(set); waiting=[]
    for sid, records in by_student.items():
        if not all(a.approved for a in records):
            waiting.append(sid); continue
        codes={e.code.value for a in records for e in a.errors}
        if not codes:
            codes={"NO_OBSERVED_ERROR" if all(a.total_score==a.max_score for a in records) else "NEEDS_TEACHER_REVIEW"}
        for code in codes: members[code].add(sid)
    return GroupResult(lesson_id=req.lesson_id,total_students=len(by_student),waiting_review=sorted(waiting),groups=[Group(code=k,student_ids=sorted(v),count=len(v)) for k,v in sorted(members.items())])
