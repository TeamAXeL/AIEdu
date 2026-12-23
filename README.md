> v0.2 업데이트: 먼저 INTEGRATION_V02.md를 읽어주세요. 아래는 원본 초안 참고입니다.

# AXeL AI 모듈 — 12/24 통합용
교사용 웹의 AI 백엔드 초안. 문제 생성 기능 없음. 팀 기존 저장소에 병합한 것은 아님.

## 실행 (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:AXEL_PROVIDER="gemini"
$env:GEMINI_API_KEY="개인 API 키"
$env:GEMINI_MODEL="gemini-3.5-flash-lite"
python -m unittest discover -s tests -v
python -m uvicorn axel.api:app --port 8000
```
다른 터미널 또는 브라우저에서 http://127.0.0.1:8000/docs 사용. OpenAI로 변경할 때 AXEL_PROVIDER=openai, OPENAI_API_KEY, OPENAI_MODEL=gpt-6.1-terra 설정. 모델 제공 여부는 계정에서 확인. API 호출은 비용 발생 가능. .env.example은 참고용이고 자동 로드하지 않는다. 키는 프론트·Git·노션에 넣지 않는다.

## 유진 연동
- 기존 FastAPI 앱이면 axel 패키지를 복사하여 함수 직접 호출하거나 별도 서비스로 실행. OpenAPI 명세 openapi.json 제공.
- POST /ai/rubric: Question -> Rubric (approved=false)
- POST /ai/recognize: RecognitionRequest (base64 이미지, MIME, 가상/성인 데모 확인) -> Recognition (approved=false)
- POST /ai/assess: AssessRequest(교사 확정 문항·루브릭·전사) -> Assessment (approved=false)
- POST /ai/group: GroupRequest(동일 차시의 확정 Assessment 목록) -> GroupResult
- POST /ai/feedback/student: StudentFeedbackRequest(현재 확정 결과, 이전 확정 이력, 관찰 메모) -> Feedback (초안)
- POST /ai/feedback/group: GroupFeedbackRequest -> Feedback (초안)

DB는 유진 담당: teacher account/session, question ID, rubric version, original image reference, OCR 교사 수정·승인, assessment AI 원본 및 교사 수정·승인, feedback AI 원본 및 교사 수정·승인을 저장. 이 예제는 stateless이므로 승인 여부를 요청 데이터로 받는다. 실제 서비스에서는 교사 세션 및 DB의 승인 상태를 신뢰 원천으로 사용(클라이언트가 approved=true 보내는 것만 믿지 말 것). 기존 확정 루브릭 변경 시 새 version, 채점 결과는 rubric_version에 연결. 교사 점수 편집 후 서버에서 재합산 및 범위 검증. 날짜/차시 순서로 이전 이력 정렬, 같은 문항/답안 중복 저장 방지. 학습군은 복수 소속으로 count 합계가 학급 크기를 초과할 수 있음. 미승인 학생은 pending으로 분리. NO_OBSERVED_ERROR는 해당 평가에서 오류 미관찰이지 성취수준이나 학생의 고정 능력 판정 아님.

## 데모 데이터
data/questions.json: 외부 기존 문항 사례 2개의 요약 (교사 등록 전 확인 필요).
data/rubrics.json: AXeL 개발용 루브릭 초안, 공식 루브릭/교사 검증 아님.
data/synthetic_answers.json: 15명 가상 학생 × 2차시 30건, 텍스트와 임시 라벨. 실제 학생 아님; 채점 라벨 교사 검토 필요.
data/error_taxonomy.json: 선행연구 바탕 운영 분류 제안.
make_data.py로 재생성. 가상 답안 10장을 팀원이 직접 손으로 써 촬영한 뒤 OCR 평가.
교사 1인 시연에서만 사용. 미성년자 실제 데이터/사진은 이 프로토타입 외부 API에 업로드하지 않는다. 가상 데이터 및 성인이 작성한 데모 답안만. 이미지 메타데이터 제거는 하지만 화면에 이름·학번이 보이면 업로드 전 가려야 한다. 데이터/관찰 메모에도 식별 정보 금지. 실제 사용은 학교 승인, 계약·보안 검토, 개인정보 처리 절차 후 별도로 개발. 이미지에는 답안 영역만 포함. PDF는 프론트 또는 백엔드에서 페이지별 PNG 변환 후 개별 요청; PDF 자체 업로드는 이 버전 미구현.

## 검증
python -m unittest discover -s tests -v
12개 모의 응답/HTTP 및 API 스키마/검증 테스트 통과(실제 API 호출 아님).
선택적 유료/무료 API 테스트:
python evaluate.py --live --split holdout_candidate --limit 4
결과 live_results.json: MAE, 완전일치율, 관측 라벨 macro F1, 실패율 확인. 평가 입력에 정답 라벨은 전달하지 않음. CLI의 approved=True는 개발용 승인 모의 상태. 임시 라벨 기준 값은 교사 채점 정확도로 해석 금지. 보안상 배포 전 인증/권한/속도제한 및 로그·삭제 정책 구현 필요.
