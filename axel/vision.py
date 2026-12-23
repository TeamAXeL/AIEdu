import base64, io
from PIL import Image, ImageOps
from .schemas import RecognitionRequest, RecognitionDraft, Recognition
from .provider import Provider

def recognize(req: RecognitionRequest, provider: Provider) -> Recognition:
    raw=base64.b64decode(req.image_base64,validate=True)
    if len(raw)>7_500_000: raise ValueError("Image too large")
    # Decode and re-encode: remove metadata; confirm format and bound dimensions.
    with Image.open(io.BytesIO(raw)) as im:
        if Image.MIME.get(im.format)!=req.mime_type or im.width*im.height>20_000_000:
            raise ValueError("Invalid format or oversized image")
        im=ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((2200,2200))
        buf=io.BytesIO(); im.save(buf,format="PNG")
    draft=provider.generate("학생 답안 이미지의 원문만 전사. 틀린 수식도 고치지 말고 줄바꿈과 기호를 유지. 읽기 어려운 곳은 [판독불가] 표기하고 uncertain_segments에 위치/내용을 기록. 이름 등 개인정보는 전사하지 않는다. 도형에 쓰인 표식은 diagram_notes에 적되 추정하지 마라. 채점하지 않는다.",{},RecognitionDraft,(buf.getvalue(),"image/png"))
    return Recognition(answer_id=req.answer_id,approved=False,**draft.model_dump())

from .schemas import DocumentRecognitionRequest
def recognize_pdf(req: DocumentRecognitionRequest, provider: Provider) -> Recognition:
    """One explicitly selected PDF page is one demo answer; no blind student matching."""
    import fitz
    raw=base64.b64decode(req.pdf_base64,validate=True)
    if len(raw)>7_500_000 or not raw.startswith(b"%PDF-"): raise ValueError("Invalid or oversized PDF")
    with fitz.open(stream=raw,filetype="pdf") as doc:
        if doc.needs_pass or req.page_number>len(doc): raise ValueError("Encrypted PDF or invalid page")
        page=doc[req.page_number-1]
        max_dim=max(page.rect.width,page.rect.height)
        if max_dim<=0: raise ValueError("Invalid page dimensions")
        scale=min(3,2200/max_dim)
        pic=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
        b64=base64.b64encode(pic.tobytes("png")).decode()
    return recognize(RecognitionRequest(answer_id=req.answer_id,image_base64=b64,mime_type="image/png",synthetic_or_adult_demo=True),provider)
