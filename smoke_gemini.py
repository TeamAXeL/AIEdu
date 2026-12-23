"""One real API request on a synthetic example. May consume API quota."""
import argparse, os, sys
from pydantic import BaseModel
from axel.provider import HttpProvider,ProviderError
class Ping(BaseModel):
    result:str
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--live",action="store_true",required=True)
    ap.parse_args()
    if not os.getenv("GEMINI_API_KEY"):
        print("GEMINI_API_KEY missing; set it in your terminal. No API request made.",file=sys.stderr)
        return 2
    try:
        r=HttpProvider("gemini").generate("Return result exactly OK.",{"demo":"synthetic"},Ping)
        if r.result!="OK": raise ProviderError("Unexpected smoke output")
    except ProviderError as e:
        print(str(e),file=sys.stderr); return 1
    print("Gemini API connection verified:",os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite"))
    return 0
if __name__=="__main__": raise SystemExit(main())
