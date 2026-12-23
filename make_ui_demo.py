"""Produce front-end request/response fixtures from PROVISIONAL synthetic labels, not AI predictions."""
import json
from pathlib import Path
from axel.schemas import Assessment,CriterionScore,ErrorFinding
from axel.read_models import ViewRequest,Lesson,project,StudentViewRequest,student_view
D=Path(__file__).parent/"data"
def generate():
    rows=json.loads((D/"synthetic_answers.json").read_text(encoding="utf-8"))
    questions=json.loads((D/"questions.json").read_text(encoding="utf-8"))
    maxes={q["question_id"]:q["max_score"] for q in questions}
    assessments=[]
    for a in rows:
        assessments.append(Assessment(student_id=a["student_id"],lesson_id=a["lesson_id"],answer_id=a["answer_id"],question_id=a["question_id"],rubric_version=1,total_score=a["expected_total"],max_score=maxes[a["question_id"]],approved=True,scores=[CriterionScore(criterion_id=k,score=v,evidence="",reason="가상 라벨 예시; 교사 검증 아님") for k,v in a["expected_scores"].items()],errors=[ErrorFinding(code=c,evidence="",explanation="가상 라벨 예시") for c in a["expected_errors"]],review_notes=[]))
    # Simulate one outstanding review + one missing answer in current lesson.
    assessments=[a.model_copy(update={"approved":False}) if a.lesson_id=="L2" and a.student_id=="S014" else a for a in assessments if not(a.lesson_id=="L2" and a.student_id=="S015")]
    req=ViewRequest(roster=[f"S{i:03}" for i in range(1,16)],lessons=[Lesson(lesson_id="L1",title="합동 조건 판별"),Lesson(lesson_id="L2",title="합동 조건의 의미")],current_lesson_id="L2",assessments=assessments,feedback_status={"S001":"delivered","S002":"draft"})
    sr=StudentViewRequest(**req.model_dump(),student_id="S002")
    out=D/"ui_demo";out.mkdir(exist_ok=True)
    for name,obj in [("lesson_request",req),("lesson_response",project(req)),("student_request",sr),("student_response",student_view(sr))]:
        (out/(name+".json")).write_text(obj.model_dump_json(indent=2),encoding="utf-8")
    (out/"README.txt").write_text("모든 데이터는 가상 임시 라벨 기반, 실제 AI 추론이나 교사 승인 아님. UI 개발 및 로컬 테스트 전용. approved 값은 시뮬레이션 상태.",encoding="utf-8")
if __name__=="__main__": generate()
