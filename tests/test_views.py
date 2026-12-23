import unittest
from axel.read_models import *
from axel.schemas import Assessment,CriterionScore,ErrorFinding,ErrorCode
from fastapi.testclient import TestClient
from axel.api import app

def a(s,l,score,approved=True,error=None):
    return Assessment(student_id=s,lesson_id=l,answer_id=f"{s}-{l}",question_id="Q1",rubric_version=1,
      total_score=score,max_score=10,approved=approved,scores=[CriterionScore(criterion_id="C1",score=score,evidence="",reason="가상")],errors=[ErrorFinding(code=error,evidence="",explanation="가상")] if error else [],review_notes=[])
def req():
    return ViewRequest(roster=["S001","S002","S003","S004"],lessons=[Lesson(lesson_id="L1",title="1차시"),Lesson(lesson_id="L2",title="2차시")],current_lesson_id="L2",assessments=[a("S001","L1",5,error=ErrorCode.CONCEPT),a("S001","L2",6,error=ErrorCode.CONCEPT),a("S002","L1",7,error=ErrorCode.OMISSION),a("S002","L2",10),a("S003","L2",9,False)],feedback_status={"S002":"approved"})
class ViewsTests(unittest.TestCase):
    def test_metrics(self):
        r=project(req())
        self.assertEqual((r.mean_score,r.confirmed_count,r.mastery_percent,r.missing_count,r.waiting_review_count,r.feedback_pending_count),(8,2,50,1,1,1))
        self.assertEqual(r.repeated_error_students,["S001"])
        self.assertEqual([(g.code,g.count) for g in r.groups],[("A",1),("D",1)])
        self.assertEqual({(x.from_group,x.to_group) for x in r.transitions},{("A","A"),("C","D")})
    def test_current_draft_not_aggregate(self):
        r=project(req())
        self.assertEqual(r.students[2].score,9)
        self.assertIsNone(r.students[2].primary_group)
    def test_student(self):
        r=student_view(StudentViewRequest(**req().model_dump(),student_id="S001"))
        self.assertEqual(len(r.history),1)
        self.assertEqual(r.current.score,6)
    def test_duplicate(self):
        v=req().model_dump(); v["assessments"]+=v["assessments"][:1]
        with self.assertRaises(ValueError): ViewRequest.model_validate(v)
    def test_api(self):
        client=TestClient(app)
        r=client.post("/ai/views/lesson",json=req().model_dump(mode="json"))
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["mean_percent"],80)
        self.assertEqual(client.get("/health").json()["remote_verified"],False)
