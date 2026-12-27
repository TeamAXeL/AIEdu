import unittest, json, base64, io, os
from pathlib import Path
from PIL import Image
import httpx
from axel.schemas import *
from axel.rubric import recommend_rubric
from axel.vision import recognize
from axel.assessment import assess
from axel.grouping import group
from axel.feedback import student_feedback, group_feedback
from axel.provider import HttpProvider, ProviderError
from axel.api import app
from fastapi.testclient import TestClient
from unittest.mock import patch
D=Path(__file__).parents[1]/"data"
def read(n): return json.loads((D/n).read_text(encoding="utf-8"))
Q=Question.model_validate(read("questions.json")[0])
R=Rubric.model_validate(read("rubrics.json")[0])
A=read("synthetic_answers.json")[0]
class FakeProvider:
    def __init__(self,result): self.result=result
    def generate(self,instruction,payload,schema,image=None): return schema.model_validate(self.result)
def request(approved=True):
    return AssessRequest(student_id=A["student_id"],lesson_id=A["lesson_id"],question=Q,rubric=R.model_copy(update={"approved":approved}),answer=Recognition(answer_id=A["answer_id"],text=A["text"],uncertain_segments=[],diagram_notes=[],approved=approved))
def draft():
    return {"scores":[{"criterion_id":k,"score":s,"evidence":"AB=DE","reason":"테스트"} for k,s in A["expected_scores"].items()],"errors":[],"review_notes":[]}
def feedback_data(): return {"strengths":["조건 제시"],"diagnosis":[],"student_feedback":"조건을 확인하세요.","teacher_actions":["대응 표시"],"history_usage":"이력 없음"}
class TestPipeline(unittest.TestCase):
    def test_dataset(self):
        rows=read("synthetic_answers.json")
        self.assertEqual(len(rows),30)
        self.assertEqual(len({a["answer_id"] for a in rows}),30)
        self.assertTrue(all(sum(x["expected_scores"].values())==x["expected_total"] for x in rows))
    def test_rubric(self):
        r=recommend_rubric(Q,FakeProvider({c.criterion_id: {"label": c.label, **{f"score_{level.score}": level.description for level in c.levels}} for c in R.criteria}))
        self.assertFalse(r.approved)
    def test_vision(self):
        b=io.BytesIO(); Image.new("RGB",(32,32),"white").save(b,format="PNG")
        req=RecognitionRequest(answer_id="A",image_base64=base64.b64encode(b.getvalue()).decode(),mime_type="image/png",synthetic_or_adult_demo=True)
        out=recognize(req,FakeProvider({"text":"AB=DE","uncertain_segments":[],"diagram_notes":[]}))
        self.assertFalse(out.approved)
    def test_pdf(self):
        import fitz
        from axel.vision import recognize_pdf
        with fitz.open() as doc:
            page=doc.new_page(); page.insert_text((72,72),"AB=DE")
            raw=doc.tobytes()
        req=DocumentRecognitionRequest(answer_id="PDF1",pdf_base64=base64.b64encode(raw).decode(),synthetic_or_adult_demo=True)
        out=recognize_pdf(req,FakeProvider({"text":"AB=DE","uncertain_segments":[],"diagram_notes":[]}))
        self.assertEqual(out.text,"AB=DE")
        self.assertFalse(out.approved)
    def test_assess(self):
        a=assess(request(),FakeProvider(draft()))
        self.assertEqual(a.total_score,10)
        self.assertFalse(a.approved)
    def test_unapproved(self):
        with self.assertRaises(ValueError): assess(request(False),FakeProvider(draft()))
    def test_overflow(self):
        d=draft(); d["scores"][0]["score"]=99
        with self.assertRaises(ValueError): assess(request(),FakeProvider(d))
    def test_bad_evidence(self):
        d=draft(); d["scores"][0]["evidence"]="made up"
        with self.assertRaises(ValueError): assess(request(),FakeProvider(d))
    def test_group(self):
        a=assess(request(),FakeProvider(draft()))
        self.assertEqual(group(GroupRequest(lesson_id="L1",assessments=[a])).waiting_review,["S001"])
        a=a.model_copy(update={"approved":True})
        self.assertEqual(group(GroupRequest(lesson_id="L1",assessments=[a])).groups[0].code,"NO_OBSERVED_ERROR")
    def test_feedback(self):
        a=assess(request(),FakeProvider(draft())).model_copy(update={"approved":True})
        self.assertFalse(student_feedback(StudentFeedbackRequest(current=a),FakeProvider(feedback_data())).approved)
        self.assertFalse(group_feedback(GroupFeedbackRequest(lesson_id="L1",group_code="NO_OBSERVED_ERROR",assessments=[a]),FakeProvider(feedback_data())).approved)
        self.assertFalse(group_feedback(GroupFeedbackRequest(lesson_id="L1",group_code="D",assessments=[a]),FakeProvider(feedback_data())).approved)
    def test_api_schema(self):
        client=TestClient(app)
        self.assertEqual(len(client.get("/openapi.json").json()["paths"]),12)
        self.assertEqual(client.post("/ai/group",json={"lesson_id":"L1","assessments":[]}).status_code,200)
    def test_mock_gemini_http(self):
        def handler(req):
            self.assertIn("generateContent",str(req.url))
            return httpx.Response(200,json={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps(feedback_data())}]}}]})
        with patch.dict(os.environ,{"GEMINI_API_KEY":"mock"}):
            p=HttpProvider("gemini",httpx.Client(transport=httpx.MockTransport(handler)))
            self.assertEqual(p.generate("x",{},FeedbackDraft).history_usage,"이력 없음")
    def test_mock_openai_http(self):
        def handler(req):
            self.assertEqual(json.loads(req.content)["store"],False)
            return httpx.Response(200,json={"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":json.dumps(feedback_data())}]}]})
        with patch.dict(os.environ,{"OPENAI_API_KEY":"mock"}):
            p=HttpProvider("openai",httpx.Client(transport=httpx.MockTransport(handler)))
            self.assertEqual(p.generate("x",{},FeedbackDraft).history_usage,"이력 없음")
if __name__=="__main__": unittest.main()
