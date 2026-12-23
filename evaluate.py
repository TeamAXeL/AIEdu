"""Opt-in live evaluation on synthetic text only. Requires API key; may incur cost.
Provisional labels are not teacher gold. Never use these results as field validity."""
import argparse, json, time
from pathlib import Path
from statistics import mean
from axel.schemas import *
from axel.assessment import assess
from axel.provider import HttpProvider
D=Path(__file__).parent/"data"
def read(n): return json.loads((D/n).read_text(encoding="utf-8"))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true",required=True)
    p.add_argument("--limit",type=int,default=4)
    p.add_argument("--split",choices=["development","holdout_candidate"],default="holdout_candidate")
    p.add_argument("--out",default="live_results.json")
    args=p.parse_args()
    if not 1<=args.limit<=30: p.error("limit 1–30")
    qs={q.question_id:q for q in map(Question.model_validate,read("questions.json"))}
    rs={r.question_id:r.model_copy(update={"approved":True}) for r in map(Rubric.model_validate,read("rubrics.json"))}
    rows=[r for r in read("synthetic_answers.json") if r["split"]==args.split][:args.limit]
    provider=HttpProvider(); output=[]
    for r in rows:
        t=time.monotonic()
        req=AssessRequest(student_id=r["student_id"],lesson_id=r["lesson_id"],question=qs[r["question_id"]],rubric=rs[r["question_id"]],answer=Recognition(answer_id=r["answer_id"],text=r["text"],uncertain_segments=[],diagram_notes=[],approved=True))
        try:
            a=assess(req,provider)
            output.append({"answer_id":r["answer_id"],"expected_total":r["expected_total"],"predicted_total":a.total_score,"expected_errors":r["expected_errors"],"predicted_errors":[e.code.value for e in a.errors],"assessment":a.model_dump(mode="json"),"seconds":time.monotonic()-t})
        except (ValueError,RuntimeError) as e:
            output.append({"answer_id":r["answer_id"],"failure":str(e),"seconds":time.monotonic()-t})
    good=[r for r in output if "predicted_total" in r]
    mae=mean(abs(r["predicted_total"]-r["expected_total"]) for r in good) if good else None
    exact=mean(r["predicted_total"]==r["expected_total"] for r in good) if good else None
    labels=sorted({e.value for e in ErrorCode})
    label_stats={}
    for code in labels:
        tp=sum(code in r["expected_errors"] and code in r["predicted_errors"] for r in good)
        fp=sum(code not in r["expected_errors"] and code in r["predicted_errors"] for r in good)
        fn=sum(code in r["expected_errors"] and code not in r["predicted_errors"] for r in good)
        label_stats[code]={"tp":tp,"fp":fp,"fn":fn,"f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    f1s=[v["f1"] for v in label_stats.values() if v["f1"] is not None]
    result={"warning":"Synthetic, provisional labels; approval is fixture simulation only. Not teacher evaluation.","provider":provider.provider,"requested":len(rows),"successful":len(good),"mae":mae,"exact_match":exact,"macro_f1_observed_labels":mean(f1s) if f1s else None,"label_stats":label_stats,"rows":output}
    Path(args.out).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},ensure_ascii=False,indent=2))
if __name__=="__main__": main()
