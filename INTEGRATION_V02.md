# AXeL AI v0.2 — 프론트·백엔드 연동
12/22 구현 초본. 기존 디자인 7개 화면 유지. 프론트엔드 및 교사 DB는 기존 팀 담당.

## 우선 실행 (Windows PowerShell)
```powershell
cd axel_ai_v02
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
Google AI Studio https://aistudio.google.com/apikey 에서 무료 티어 프로젝트의 API 키 생성. 키는 채팅/노션/깃허브/프론트에 붙이지 말 것. 현재 터미널에만 등록:
```powershell
$secure = Read-Host "Gemini API key" -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", $secure).Password
$env:AXEL_PROVIDER = "gemini"
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
python smoke_gemini.py --live
```
실제 호출 1회(무료 할당량 또는 설정에 따라 비용이 발생할 수도 있음), 성공 시 연결 확인 출력. 계정에서 모델 ID와 무료 할당 여부를 확인. 401/403/404/429 오류는 적절한 힌트 출력(비밀키/본문 출력 금지).
```powershell
python -m uvicorn axel.api:app --host 127.0.0.1 --port 8000
```
http://127.0.0.1:8000/docs 에서 API 테스트. /health는 로컬 설정만 확인하며 실제 연결을 뜻하지 않음.

## 화면별 API 연결
| 화면 | 백엔드 함수 / API | 데이터 |
|---|---|---|
| 대시보드 | POST /ai/views/lesson | 반 평균, 미제출/확인 대기, 피드백 대기, 반복 오류, 차시 추이, 오류 분포, 학생 답안·채점 기록 |
| 평가 설정 | POST /ai/rubric | 교사 입력 문항, 모범답안, 성취기준, 총 배점 → 기준별 부분점수 제안 |
| 답안 업로드 | POST /ai/recognize 또는 /ai/recognize/pdf | 전사, 판독 불가 표시, 도형 기록 → 교사 수정 후 확정 |
| 진단 결과 | POST /ai/assess, /ai/views/lesson | 루브릭 요소별 점수, 근거, 오류 코드, 검토 상태 및 총점 |
| 학습군 분석 | POST /ai/views/lesson, 기존 /ai/group | A/B/C/D/E 표시군, 구성 학생, 지도 방향, 차시 이동 및 원래 다중 오류 그룹 |
| 맞춤형 피드백 | POST /ai/feedback/student /ai/feedback/group | 현재 확정 평가, 이전 평가, 교사 메모 기반 초안; 군별은 표시 코드 A~E 또는 원래 오류 코드 |
| 학생 상세 | POST /ai/views/student | 현재 점수·오류·학습군, 이전 확정 차시 이력, 교사 메모 |

data/ui_demo/lesson_request.json → lesson_response.json, student_request.json → student_response.json 참고.
이것은 30건 가상 임시 라벨에서 생성한 UI용 fixture이며 실제 AI 모델 산출물 또는 교사 승인 아님.
재생성: python make_ui_demo.py.
원본 API/단위 테스트 유지, 총 10 API 경로(POST 9개 + health GET 1개).
기존 프론트가 직접 Gemini에 요청하지 않고 기존 백엔드가 Python 함수 또는 이 API를 호출하도록 한다.

## 대시보드 계산 정의
- 모든 통계와 학습군은 교사가 확정한 답안만 반영. 진단 테이블의 가채점은 별도 review_required 상태.
- 한 차시/학생당 1문항 답안 프로토타입. 여러 문항은 추후 DB 및 집계 규칙 확장.
- 반 평균은 점수/만점 비율의 평균. 만점이 동일하면 원점수 평균도 반환.
- 성취기준 도달률: 교사가 설정한 점수 비율 cutoff 이상인 확정 답안 수 / 교사 확정 답안 수. 기본 80%는 개발용 예시 규칙, 공식 성취수준 판정이 아님. 필요시 cutoff를 변경.
- 상/중/하는 임시 점수 구간 (상 ≥ cutoff, 중 ≥ 50%, 하 나머지), 교육과정 공식 등급 아님.
- 오류 분포: 전체 오류 관측 건수 중 코드별 비율, 한 학생 복수 오류 포함.
- 주의 학습군: 직전 확정 차시와 현재 확정 차시에서 같은 오류가 반복된 학생.
- 표시군 A(개념), B(대응), C(근거/논리), E(표현·추가 확인), D(만점·오류 미관찰). 화면의 4개 군에 더해 E를 임시로 추가. 복수 오류는 A→B→C→E 우선순위로 1개 표시군 결정하고 다른 오류들도 그대로 저장. 공식 그룹 분류가 아니며 교사 조정 필요. 감점 있으나 오류 코드가 없으면 그룹 미배정. 학습군 이동은 직전/현재 양쪽 확정 및 분류 완료 학생만 집계.
- 피드백 대기: 확정 답안 중 피드백 승인·전달되지 않은 학생 수.

## 업로드
PDF는 base64의 pdf_base64, page_number(1부터 시작), synthetic_or_adult_demo=true, answer_id를 전송한다. 선택한 한 페이지를 로컬에서 래스터 이미지로 바꾸어 Gemini에 보내고 답안을 반환. PDF 자동 학생-페이지 매칭, 다중 파일 업로드, 이미지 내 복잡한 도형 추론은 미구현. UI가 학생과 페이지를 명시적으로 연결해야 한다. 이미지/텍스트 모두 가상 또는 성인 데모만 허용; 실제 미성년 학생 정보를 넣지 말 것.

## 교사 확정 및 기존 백엔드 역할
서버/DB가 교사 인증과 권한을 관리하고 AI가 반환한 초안, 수정 이력, 승인 상태를 저장한다. 이 독립 모듈은 stateless 이므로 요청에 포함된 approved 값은 반드시 백엔드가 실제 승인 기록에서 생성해야 한다. 브라우저에서 그냥 true를 전송하는 방식은 실제 서비스에 사용하면 안 된다. 교사 수정 후 점수/근거 재검증, 루브릭 버전 관리, 교사 메모 및 피드백 전달 상태, 중복 답안 방지, 원본 파일 기록 담당은 팀 백엔드와 합의.
현재 학생 상세의 이전 차시 피드백 상태는 DB 입력이 없어서 none으로 나온다. 화면에서 필요하면 백엔드 DB에서 추가한다.
문항/루브릭 수정·다시 추천은 기존 API 호출, 저장/버전 증가 및 승인 처리 별도 담당.
Gemini 무료 사용에서 실제 학생 정보를 전송하지 말 것. 원본 이미지의 식별 정보는 전송 전에 직접 제거하고 데이터 접근/삭제 정책은 운영 전 검토.

## 테스트 상태
18개 로컬 단위 테스트 PASS. API 요청은 모의 HTTP 및 FakeProvider로 테스트, 실제 Gemini API 키 미설정으로 원격 호출 없음. PDF 한 페이지 변환은 실제 로컬 PyMuPDF로 검증했으나 실제 손글씨 OCR 정확도 검증은 별도.
실제 실행 순서: smoke_gemini.py --live → 1개 루브릭 → 1개 이미지 → 교사 확인 → 1개 채점/피드백.
실제 텍스트 평가 선택 명령: python evaluate.py --live --split holdout_candidate --limit 4 (가상 임시 라벨 기준).
공식 API 참고: https://ai.google.dev/gemini-api/docs/structured-output , https://ai.google.dev/gemini-api/docs/image-understanding
