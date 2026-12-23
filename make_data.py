"""Build synthetic fixtures, not human-scored or real student records."""
import json
from pathlib import Path
from axel.schemas import Question,Rubric,Criterion,Level
P=Path(__file__).parent/"data"
standard="삼각형의 합동 조건을 이해하고, 이를 이용하여 두 삼각형이 합동인지 판별할 수 있다."
source="https://whatquiz.co.kr/curriculum/2022/middle/math/03-04/ (기존 학습지 예시 1, 3의 요약; 실제 평가에는 교사가 출처·사용 적절성 확인 후 등록)"
q1=Question(question_id="Q01",standard_code="9수03-04",standard_text=standard,prompt="△ABC, △DEF에서 AB=DE=5cm, BC=EF=7cm, ∠B=∠E=50°이다. 합동 여부와 그 조건을 설명하라.",reference_answer="AB=DE, BC=EF, ∠B=∠E이며 두 변 사이의 각이 같으므로 SAS 합동. △ABC≡△DEF.",source=source,max_score=10)
q2=Question(question_id="Q02",standard_code="9수03-04",standard_text=standard,prompt="세 각의 크기가 각각 같은 두 삼각형은 언제나 합동인가? 예를 들어 설명하라.",reference_answer="아니다. 예를 들어 한 변의 길이가 각각 2cm, 4cm인 정삼각형은 각이 모두 60°이지만 변의 길이가 다르므로 합동이 아니다.",source=source,max_score=10)
def c(i,label,descs): return Criterion(criterion_id=i,label=label,max_score=len(descs)-1,levels=[Level(score=n,description=d) for n,d in enumerate(descs)])
r1=Rubric(question_id=q1.question_id,version=1,approved=False,criteria=[
 c("C1","주어진 대응 조건",["없거나 모두 틀림","한 쌍 정확","두 쌍 정확","세 쌍 정확"]),
 c("C2","합동 조건과 근거",["없거나 잘못된 조건","SAS를 쓰거나 두 변과 끼인각을 언급하나 연결 불명확","SAS 및 두 변·각을 연결하나 끼인각 근거 부족","두 변과 그 끼인각이 같음을 SAS로 정확히 연결"]),
 c("C3","합동 여부와 대응 결론",["합동 아님 또는 미응답","합동 판단은 정확하나 대응 순서 누락/오류","합동이고 대응 순서 정확 또는 말로 동등하게 설명"]),
 c("C4","풀이의 전달",["판독 가능한 수학적 설명 없음","일부 표현 모호하나 의미 파악 가능","서술과 기호의 의미 명확(다른 요소 오류 중복 감점 금지)"])])
r2=Rubric(question_id=q2.question_id,version=1,approved=False,criteria=[
 c("C1","합동 여부 판단",["판단 없음 또는 항상 합동","항상 합동은 아니라고 판단"]),
 c("C2","각과 변의 관계",["없거나 틀림","각이 같다는 사실만 설명","크기가 다를 수 있음을 설명","각이 같아도 대응 변 길이가 달라질 수 있음을 연결"]),
 c("C3","반례",["없거나 무효","크기가 다른 삼각형을 막연히 언급","성립 가능한 반례이나 각 또는 변 비교 불명확","같은 각과 다른 변 길이를 갖는 명확한 반례","반례의 각과 길이를 구체적으로 제시하고 비합동 근거까지 명시"]),
 c("C4","풀이의 전달",["설명 없음","일부 모호","의미 명확(다른 요소 오류 중복 감점 금지)"])])
# Each record is a proposed label for review, not gold labels from a teacher.
rows1=[
("AB=DE, BC=EF, ∠B=∠E. 두 변과 끼인각이 같으므로 SAS 합동이다. △ABC≡△DEF.",[3,3,2,2],[]),
("AB=DE, BC=EF, ∠B=∠E. SSS 합동이다. △ABC≡△DEF.",[3,0,2,2],["CONCEPT_ERROR"]),
("AB=DE, BC=EF, ∠B=∠E. SAS. △ABC≡△DFE.",[3,1,1,2],["CORRESPONDENCE_ERROR","REASONING_OMISSION"]),
("SAS 합동이다.",[0,1,1,2],["REASONING_OMISSION"]),
("AB=DE, BC=EF. 두 변이 같아서 합동이다.",[2,0,1,2],["CONCEPT_ERROR"]),
("AB=DE, BC=EF, ∠B=∠E. 두 변과 끼인각이 같으므로 SAS이지만 합동이 아니다.",[3,3,0,2],["CONCLUSION_ERROR"]),
("AB=DE, BC=EF, ∠B=∠E. AC=DF도 주어졌으므로 SSS 합동. △ABC≡△DEF.",[3,0,2,2],["UNSUPPORTED_REASONING","CONCEPT_ERROR"]),
("AB=DE, BC=EF, ∠B=∠E. 두 변과 사이각이 같다. 그래서 A-D, B-E, C-F 순서로 합동.",[3,3,2,2],[]),
("AB=DE, BC=EF, ∠A=∠D. SAS 합동이다.",[2,0,1,2],["CORRESPONDENCE_ERROR","CONCEPT_ERROR"]),
("",[0,0,0,0],["INCOMPLETE"]),
("AB=DE, BC=EF, ∠B=∠E. 이 세 조건으로 SAS 합동. △ABC≡△DEF.",[3,2,2,2],["REASONING_OMISSION"]),
("삼각형의 내각의 합은 180도이다.",[0,0,0,2],["OFF_TASK"]),
("AB=DE, BC=EF, ∠B=∠E. 두 변과 끼인각이 같아서 SAS. △ABC=△DEF (합동이라는 뜻).",[3,3,2,2],["NOTATION_ERROR"]),
("AB=DE, BC=EF. ∠B=∠E까지 같아서",[3,0,0,2],["INCOMPLETE"]),
("AB=DE, BC=EF, ∠B=∠E. 두 변 사이의 각도 같으니 두 삼각형은 합동이고 A는 D, B는 E, C는 F와 대응한다.",[3,3,2,2],[])
]
rows2=[
("아니다. 변이 2cm인 정삼각형과 4cm인 정삼각형은 모두 각이 60도지만 변이 달라 합동이 아니다.",[1,3,4,2],[]),
("그렇다. AAA 합동 조건이다.",[0,0,0,2],["CONCEPT_ERROR"]),
("아니다. 각은 같아도 길이는 달라질 수 있다.",[1,3,0,2],["REASONING_OMISSION"]),
("아니다. 큰 삼각형과 작은 삼각형.",[1,0,1,2],["REASONING_OMISSION"]),
("그렇다. 각 세 개가 같으면 크기도 같기 때문이다.",[0,0,0,2],["CONCEPT_ERROR"]),
("아니다. 한 삼각형을 두 배로 확대하면 각은 그대로이고 변은 두 배다. 합동은 아니다.",[1,3,3,2],[]),
("아니다. 정삼각형 두 개의 각각 60도 각은 같아도 변의 길이가 서로 다를 수 있다.",[1,3,3,2],[]),
("아니다. 한 변이 3cm인 정삼각형과 5cm인 정삼각형. 둘 다 세 각이 60도이고 크기가 다르다.",[1,3,4,2],[]),
("아니다. 각 60도인 삼각형과 각 90도인 삼각형.",[1,0,0,2],["CONCEPT_ERROR","UNSUPPORTED_REASONING"]),
("",[0,0,0,0],["INCOMPLETE"]),
("세 각의 크기가 같아도 한쪽을 확대할 수 있다. 따라서 항상 합동은 아니다.",[1,3,2,2],["REASONING_OMISSION"]),
("삼각형 넓이는 밑변 곱하기 높이 나누기 2.",[0,0,0,2],["OFF_TASK"]),
("아니다. 2cm, 4cm인 정삼각형은 각이 모두 60도지만 길이가 다르다.",[1,3,4,2],[]),
("아니다. 예를 들면 정삼각형이",[1,0,1,2],["INCOMPLETE"]),
("항상 합동은 아니다. 각이 각각 60도인 두 정삼각형의 변이 1cm와 3cm이면 서로 포개지지 않는다.",[1,3,4,2],[])
]
records=[]
for j,rows in enumerate([rows1,rows2],1):
 for i,(txt,scores,errors) in enumerate(rows,1):
    records.append({"answer_id":f"A{j}-{i:02}","student_id":f"S{i:03}","lesson_id":f"L{j}","question_id":f"Q{j:02}","text":txt,"expected_scores":dict(zip(["C1","C2","C3","C4"],scores)),"expected_total":sum(scores),"expected_errors":errors,"label_status":"synthetic_provisional_not_teacher_verified","split":"development" if i<=10 else "holdout_candidate"})
def write(name,v): (P/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
write("questions.json",[q.model_dump(mode="json") for q in [q1,q2]])
write("rubrics.json",[r.model_dump(mode="json") for r in [r1,r2]])
write("synthetic_answers.json",records)
write("achievement_standards.json",[{"code":"9수03-04","text":standard,"source":"교육부 고시 제2022-33호 별책8 p.37","official_notice":"https://www.moe.go.kr/boardCnts/viewRenew.do?boardID=141&boardSeq=93458","scope":"중학교 1~3학년군; 시연 중1 작도와 합동"}])
write("error_taxonomy.json",[
 {"code":k,"definition":v,"instruction":a} for k,v,a in [
 ("CONCEPT_ERROR","합동 조건의 의미를 오해하거나 적용 불가능한 조건 사용","끼인각과 비끼인각, AAA 반례 비교"),
 ("CORRESPONDENCE_ERROR","대응 대상이나 순서를 잘못 연결","꼭짓점/변/각 색 표시"),
 ("UNSUPPORTED_REASONING","그림에 보이는 사실을 가정하거나 미제시 조건 사용","주어진 조건과 추론한 사실 구분"),
 ("REASONING_OMISSION","근거 또는 연결의 필요한 단계 누락","조건→정리→판단 연결"),
 ("CONCLUSION_ERROR","조건 분석 후 합동 판단이 부정확","근거와 최종 판단의 정합성 확인"),
 ("NOTATION_ERROR","수학적 표기 자체의 오류","기호 읽기와 표현 수정"),
 ("INCOMPLETE","미완성 또는 공란","학생에게 풀이 과정 확인"),
 ("OFF_TASK","문항 요구와 다른 풀이","요구 사항 재확인")]])
