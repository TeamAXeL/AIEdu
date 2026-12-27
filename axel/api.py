from fastapi import FastAPI, HTTPException
from .schemas import *
from .provider import HttpProvider, ProviderError
from .rubric import recommend_rubric
from .vision import recognize
from .assessment import assess
from .grouping import group
from .feedback import student_feedback, group_feedback
app=FastAPI(title="AXeL AI integration preview")
def invoke(fn,*args):
    try: return fn(*args)
    except ProviderError as e: raise HTTPException(502,str(e))
    except (ValueError,OSError) as e: raise HTTPException(422,str(e))
def provider(): return HttpProvider()
@app.post("/ai/rubric",response_model=Rubric)
def rubric_route(req:Question): return invoke(recommend_rubric,req,provider())
@app.post("/ai/recognize",response_model=Recognition)
def recognize_route(req:RecognitionRequest): return invoke(recognize,req,provider())
@app.post("/ai/assess",response_model=Assessment)
def assess_route(req:AssessRequest): return invoke(assess,req,provider())
@app.post("/ai/group",response_model=GroupResult)
def group_route(req:GroupRequest): return invoke(group,req)
@app.post("/ai/feedback/student",response_model=Feedback)
def student_route(req:StudentFeedbackRequest): return invoke(student_feedback,req,provider())
@app.post("/ai/feedback/group",response_model=Feedback)
def group_feedback_route(req:GroupFeedbackRequest): return invoke(group_feedback,req,provider())

from .read_models import ViewRequest, LessonView, StudentViewRequest, StudentView, project, student_view
@app.post("/ai/views/lesson",response_model=LessonView)
def lesson_view_route(req:ViewRequest): return invoke(project,req)
@app.post("/ai/views/student",response_model=StudentView)
def student_view_route(req:StudentViewRequest): return invoke(student_view,req)

@app.get("/health")
def health():
    import os
    provider_name=os.getenv("AXEL_PROVIDER","gemini")
    # Local readiness only; never claim a remote connection.
    return {"status":"ok","provider":provider_name,"model":os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite") if provider_name=="gemini" else os.getenv("OPENAI_MODEL","gpt-6.1-terra"),"key_configured":bool(os.getenv("GEMINI_API_KEY" if provider_name=="gemini" else "OPENAI_API_KEY")),"remote_verified":False}

from .vision import recognize_pdf
@app.post("/ai/recognize/pdf",response_model=Recognition)
def recognize_pdf_route(req:DocumentRecognitionRequest): return invoke(recognize_pdf,req,provider())

from .item_spec import (
    ItemSpecRequest,
    ItemSpec,
    generate_item_spec
)

from .worksheet import (
    WorksheetRequest,
    Worksheet,
    generate_worksheet
)


@app.post("/ai/item-spec", response_model=ItemSpec)
def item_spec_route(req: ItemSpecRequest):
    return invoke(
        generate_item_spec,
        req,
        provider()
    )


@app.post("/ai/worksheet", response_model=Worksheet)
def worksheet_route(req: WorksheetRequest):
    return invoke(
        generate_worksheet,
        req,
        provider()
    )

