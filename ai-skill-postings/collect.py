"""1화 데이터 받기(실험 준비 단계): 공공기관 채용정보 조회서비스(data.go.kr 15125273) 목록조회로 진행 중 공고 전부를 받는다.
규칙은 topic.md '세는 규칙'(2026-11-11 고정). 센 곳은 API가 글로 주는 칸만이다 — 첨부 공고문·직무기술서는 API가 준 주소로
받아지지 않아(시험 25건 첨부 48개 모두 사이트 첫 화면으로 넘어감, data/attach_test.json) 11-11 강선우가 범위를 줄였다.

- 전화·이메일과 '담당자' 뒤 이름은 받는 자리에서 가린다(레드라인 메모).
- 결과: data/postings.jsonl(공고 1줄), data/collect.json(조회 시각·건수·호출 수).
- 키는 .env DATA_GO_KR_KEY. 키 값·요청 주소는 찍지 않는다.

python -I ax/episodes/2026-11-11-ai-skill-postings/collect.py
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from env import key

OUT = HERE / "data"
BASE = "https://apis.data.go.kr/1051000/recruitment"
FIELDS = ["recrutPbancTtl", "aplyQlfcCn", "prefCn", "prefCondCn", "scrnprcdrMthdExpln", "disqlfcRsn", "ncsCdNmLst"]  # 제목·응시자격·우대·우대조건·전형방법·결격사유·NCS 직무명
KST = timezone(timedelta(hours=9))
SCRUB = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[이메일]"),
    (re.compile(r"(?<!\d)0\d{1,2}[-.)\s]?\d{3,4}[-.\s]?\d{4}(?!\d)"), "[전화]"),
    (re.compile(r"(?<!\d)1[5-9]\d{2}-\d{4}(?!\d)"), "[전화]"),
    (re.compile(r"(담당자\s*[:：]?\s*)[가-힣]{2,4}"), r"\1[이름]"),
]
calls = 0


def scrub(t):
    for rx, rep in SCRUB:
        t = rx.sub(rep, t)
    return t


def page(n):
    global calls
    q = urllib.parse.urlencode({"serviceKey": key("DATA_GO_KR_KEY"), "resultType": "json", "ongoingYn": "Y", "numOfRows": 100, "pageNo": n})
    for i in range(3):
        try:
            calls += 1
            with urllib.request.urlopen(f"{BASE}/list?{q}", timeout=30) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            if str(d.get("resultCode")) != "200":
                raise RuntimeError(f"resultCode {d.get('resultCode')} {d.get('resultMsg')}")
            return d
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            if i == 2:
                raise RuntimeError(f"목록 {n}쪽 실패: {type(e).__name__}") from None  # 주소(키)가 예외 문구에 안 섞이게
            time.sleep(2 * (i + 1))
        finally:
            time.sleep(0.2)


def main():
    if not key("DATA_GO_KR_KEY"):
        sys.exit(".env에 DATA_GO_KR_KEY가 없다")
    OUT.mkdir(exist_ok=True)
    t0 = datetime.now(KST)
    first = page(1)
    total, rows, n = int(first["totalCount"]), list(first["result"]), 1
    while len(rows) < total:
        n += 1
        r = page(n)["result"]
        if not r:
            break
        rows += r
    seen, posts = set(), []
    for x in rows:
        if x["recrutPblntSn"] not in seen:
            seen.add(x["recrutPblntSn"])
            posts.append({"sn": x["recrutPblntSn"], "inst": x.get("instNm"), "begin": x.get("pbancBgngYmd"), "end": x.get("pbancEndYmd"),
                          "src": x.get("srcUrl"), "fields": {k: scrub(str(x.get(k) or "")) for k in FIELDS}})
    with open(OUT / "postings.jsonl", "w", encoding="utf-8") as f:
        for p in posts:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    meta = {"queried_at": t0.isoformat(timespec="minutes"), "finished_at": datetime.now(KST).isoformat(timespec="minutes"),
            "source": "공공데이터포털 재정경제부_공공기관 채용정보 조회서비스(data.go.kr 15125273) 목록조회, ongoingYn=Y",
            "fields": FIELDS, "totalCount": total, "rows": len(rows), "n": len(posts), "duplicates": len(rows) - len(posts), "api_calls": calls}
    (OUT / "collect.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    if len(posts) != total:
        print(f"주의: 받은 공고 {len(posts)}건 ≠ totalCount {total}(조회 중 공고가 열리거나 닫혔을 수 있다)")


if __name__ == "__main__":
    main()
