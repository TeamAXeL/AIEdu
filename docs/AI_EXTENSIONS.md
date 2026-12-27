# AXeL 신규 AI 기능 연동 가이드

## 1. 추가 기능

- 교사 등록 문항 기반 문항 정보표 작성
- AI 채점 루브릭 추천 및 부분점수 기준 작성
- 오류 유형별 10분 보충 활동지 추천
- 학습군별 수업 진행 계획 및 교사 발문 작성
- 활동 후 관찰 기준 작성

## 2. API

| Method | Endpoint | 기능 |
|---|---|---|
| POST | /ai/item-spec | 문항 정보표 작성 |
| POST | /ai/worksheet | 학습군별 보충 활동지 작성 |

전체 입출력 명세는 루트의 openapi.json 및 FastAPI /docs 참고.

## 3. 문항 정보표 API

### Request

- question: 기존 Question 객체
- rubric: 기존 Rubric 객체 또는 null

rubric을 입력하지 않으면 AI가 루브릭을 먼저 추천한다.
기존 루브릭을 입력하면 해당 루브릭을 유지한다.

### Response 주요 필드

- question_id: 문항 ID
- standard_code: 성취기준 코드
- standard_text: 성취기준 설명
- content_area: 내용 영역
- evaluation_elements: 평가 요소
- evaluation_purpose: 평가 목적
- max_score: 총배점
- estimated_difficulty: low / medium / high
- difficulty_reason: 예상 난이도 판단 근거
- criteria: 평가 요소별 부분점수와 추가 정보
- rubric: 채점 루브릭
- approved: 교사 승인 여부

criteria 배열 내부에는 criterion_id, label, max_score,
partial_credit, accepted_expressions, anticipated_errors가 포함된다.

예상 난이도 및 예상 오답은 실제 정답률이나 오류 빈도 통계가 아니다.
인정 답안 표현은 부분점수 기준과 함께 판단한다.

## 4. 보충 활동지 API

### Request

- lesson_id: 현재 차시 ID
- group_code: 대상 학습군 코드
- assessments: 현재 차시 평가 결과 배열
- history: 대상 학생들의 이전 차시 평가 배열 (선택)
- teacher_note: 교사 관찰 메모 (선택)

교사가 승인한 평가 결과만 활동지 작성에 사용한다.
history에는 대상 학습군 학생의 이전 확정 평가만 포함한다.

### Response 주요 필드

- lesson_id: 차시 ID
- group_code: 대상 학습군
- student_ids: 대상 학생 ID
- student_count: 대상 인원
- template_id: 선택한 활동 템플릿
- title: 활동지 제목
- objective: 학습 목표
- duration_minutes: 총 활동 시간
- materials: 준비물
- instructions: 학생용 활동 안내
- diagram: 도형 좌표 데이터 또는 null
- stages: 단계별 진행 시간과 교사 지도 전략
- teacher_prompts: 교사 발문
- selection_reason: 활동 선정 이유
- observation_criteria: 활동 후 관찰 기준
- history_usage: 이전 평가 이력 활용 설명
- approved: 교사 승인 여부

## 5. 보충 활동 템플릿

| 코드 | 활동 |
|---|---|
| A | 합동 조건 비교하기 |
| B | 겹쳐 보고 짝 찾기 |
| C | 근거와 결론 연결하기 |
| D | 나의 풀이 설명하고 비교하기 |
| E | 이전 풀이 돌아보고 수정하기 |

활동 시간은 3분, 3분, 4분으로 구성한다.

B 활동의 diagram 필드는 서로 합동인 두 삼각형의
좌표 정보를 제공한다. 프론트엔드에서 SVG 또는 Canvas로
좌표를 렌더링할 수 있다.

오류 유형 코드와 기존 A~E 표시 학습군 코드 모두 지원한다.
학습군 구분 기준은 웹 백엔드와 통일한다.

## 6. 교사 승인 및 AI 윤리

- AI가 신규 평가 문항을 출제하지 않는다.
- 활동지는 사전 정의한 템플릿을 활용한다.
- 모든 AI 결과는 교사 검토용 초안이다.
- 활동 템플릿 자체도 실제 교사 검토가 필요하다.
- 승인 상태 및 저장 이력은 웹 백엔드가 관리한다.
- 실제 학생 개인정보 및 API Key는 GitHub에 올리지 않는다.

## 7. 테스트 결과

- 전체 단위 및 모의 API 테스트: 24개 통과
- 문항 정보표 실제 Gemini 호출: 성공
- 자동 루브릭 추천과 문항 정보표 통합 호출: 성공
- 대응 관계 오류 학습군 활동지 Gemini 호출: 성공
- 총점 검증: 성공
- 10분 활동 시간 합계 검증: 성공

위 결과는 기능 구현 검증이며 실제 교육적 효과를
검증한 결과는 아니다.

## 8. 실행 방법

python -m unittest discover -s tests -v

python -m uvicorn axel.api:app --host 127.0.0.1 --port 8000

Swagger: http://127.0.0.1:8000/docs
