"""1화 키워드 세기(실험 돌려 보기 단계): data/postings.jsonl에서 키워드 9개가 API 글 칸 어디든 있는 공고를 센다.
규칙은 topic.md '세는 규칙'(2026-11-11 고정 — 세고 나서 바꾸지 않는다).

- 글자는 NFKC로 맞춘다(전각 ＡＩ → AI).
- 영문 키워드는 앞뒤에 다른 영문자가 붙으면 안 센다(MAIL·PAID·FAX·TAX·MAX 제외, "AI엔지니어"·"AI·데이터"는 센다).
  AI·AX·LLM·GPT는 대문자만. GPT는 ChatGPT의 GPT도 센다.
- 결과: data/count.json(N·걸린 공고 수·키워드별·칸별·걸린 공고 목록과 앞뒤 글).

python -I ax/episodes/2026-11-11-ai-skill-postings/count.py
"""
import json, re, sys, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
L = r"A-Za-z"
KW = {
    "AI": rf"(?<![{L}])AI(?![{L}])",
    "인공지능": r"인공지능",
    "생성형": r"생성형",
    "AX": rf"(?<![{L}])AX(?![{L}])",
    "GPT": rf"(?:(?<![{L}])|(?<=Chat))GPT(?![{L}])",
    "챗GPT": rf"챗GPT(?![{L}])",
    "LLM": rf"(?<![{L}])LLM(?![{L}])",
    "머신러닝": r"머신러닝",
    "딥러닝": r"딥러닝",
}
RX = {k: re.compile(v) for k, v in KW.items()}


def main():
    meta = json.loads((HERE / "data" / "collect.json").read_text(encoding="utf-8"))
    posts = [json.loads(l) for l in open(HERE / "data" / "postings.jsonl", encoding="utf-8")]
    by_kw, by_field, hits = {k: 0 for k in KW}, {}, []
    for p in posts:
        where, snips = {}, []
        for f, t in p["fields"].items():
            t = unicodedata.normalize("NFKC", t)
            for k, rx in RX.items():
                for m in rx.finditer(t):
                    where.setdefault(f, set()).add(k)
                    if len(snips) < 6:
                        snips.append(f"[{f}] …{t[max(0, m.start() - 40):m.end() + 40]}…".replace("\r", "").replace("\n", " "))
        if where:
            kws = sorted(set().union(*where.values()), key=list(KW).index)
            for k in kws:
                by_kw[k] += 1
            for f in where:
                by_field[f] = by_field.get(f, 0) + 1
            hits.append({"sn": p["sn"], "inst": p["inst"], "title": p["fields"]["recrutPbancTtl"], "kws": kws,
                         "where": {f: sorted(v, key=list(KW).index) for f, v in where.items()}, "snippets": snips})
    out = {"queried_at": meta["queried_at"], "source": meta["source"], "rule": "topic.md 세는 규칙(2026-11-11)", "keywords": KW,
           "n": len(posts), "hit": len(hits), "pct": round(100 * len(hits) / len(posts), 2) if posts else None,
           "by_keyword": by_kw, "by_field": by_field, "hits": hits}
    (HERE / "data" / "count.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("queried_at", "n", "hit", "pct", "by_keyword", "by_field")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
