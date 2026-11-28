"""3화 요약 숫자 대조: 표의 '한 줄 요약' 칸에 나온 숫자가 그 기사 원문 본문에 있는지 본다.

    python -I -X utf8 ax/episodes/2026-11-22-news-scrap/check_numbers.py r01 [r02 ...]

- 본문은 메모리에서만 읽고 저장하지 않는다(topic.md 약관 ②). 남기는 건 숫자·있음/없음·원문 주소뿐.
- 기계가 '없음'으로 본 숫자만 사람이(Claude가 눈으로) 원문을 다시 열어 확인한다 — 결과는 numbers.json의 manual 칸에 손으로 적는다.
- 정직한 User-Agent만 쓴다(check_links.UA). 본문이 안 오는 사이트는 '대조 못 함'.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_links import fetch, robots_ok, unwrap  # noqa: E402

EP = Path(__file__).resolve().parent
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
BODY_SEL = [r'itemprop=["\']articleBody["\']', r'id=["\']articleBody', r'id=["\']article_body', r'class=["\'][^"\']*(?:article_body|article-body|articleBody|news_body|story-news|article_txt|view_con|news_cnt_detail_wrap|article-view-content-div)']


def body_text(t: str) -> tuple[str, str]:
    """기사 본문 칸을 먼저 찾고, 못 찾으면 페이지 전체 글(관련 기사 제목까지 섞일 수 있어 '있음'이 후해진다)."""
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    for sel in BODY_SEL:
        m = re.search(r"<(div|section|article)[^>]*" + sel + r"[^>]*>", t)
        if m:
            seg = t[m.start(): m.start() + 60000]
            return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", seg))), "본문 칸"
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))), "페이지 전체"


def variants(tok: str) -> list[str]:
    """'18000' ↔ '18,000' ↔ '1만8000' ↔ '1만 8000'처럼 같은 수의 흔한 표기."""
    m = re.fullmatch(r"(\d)(\D+)", tok)
    if m:  # '4개월' → '4개월'·'4 개월'·'네 달'은 안 본다(숫자 표기만)
        return [tok, f"{m.group(1)} {m.group(2)}"] + ([f"{m.group(1)}%포인트", f"{m.group(1)}%p"] if m.group(2) == "%P" else [])
    raw = tok.replace(",", "")
    out = {tok, raw}
    if "." not in raw and raw.isdigit():
        n = int(raw)
        out.add(f"{n:,}")
        if n >= 10000:
            man, rest = divmod(n, 10000)
            out |= {f"{man}만{rest}" if rest else f"{man}만", f"{man}만 {rest}" if rest else f"{man}만", f"{man:,}만{rest}" if rest else f"{man:,}만"}
            if rest and rest % 1000 == 0:
                out.add(f"{man}만{rest // 1000}천")
    return [v for v in out if v]


def summary_cells(d: Path):
    lines = [l.split("\t") for l in (d / "답.txt").read_text(encoding="utf-8").splitlines() if l.count("\t") >= 3]
    if not lines:
        return []
    head = lines[0]
    si = next((i for i, h in enumerate(head) if "요약" in h), None)
    return [c[si].strip() if si is not None and si < len(c) else "" for c in lines[1:]]


def check(run: str):
    d = EP / "runs" / run
    rows = json.loads((d / "rows.json").read_text(encoding="utf-8"))
    sums = summary_cells(d)
    out = []
    for k, row in enumerate(rows):
        s = sums[k] if k < len(sums) else ""
        # 두 자리 이상·소수는 다 넣고, 한 자리 정수는 단위가 붙을 때만(4개월·7%·3배 — 11-23 처음엔 빠뜨려 '4개월 만에'를 못 봤다)
        toks = []
        for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", s):
            v, unit = m.group(0), re.match(r"\s*(%P|%|％|개월|배|명|건|곳|개|포인트|조|억|만|달러|원)", s[m.end():])
            if len(v.replace(",", "").replace(".", "")) >= 2 or "." in v:
                toks.append(v)
            elif unit:  # 한 자리는 숫자만으로 찾으면 어디에나 있다 — 단위째 찾는다
                toks.append(v + unit.group(1))
        rec = {"row": k, "url": row.get("url"), "summary": s, "numbers": []}
        if not toks:
            out.append(rec)
            continue
        u = unwrap(row.get("url") or "")
        if u and not robots_ok(u):
            rec["error"] = "robots.txt가 막음(대조 못 함)"
            out.append(rec)
            continue
        r = fetch(u)
        if r["status"] != 200 or not r["text"]:
            rec["error"] = f"원문 못 받음({r['status']})"
            out.append(rec)
            continue
        text, where = body_text(r["text"])
        page = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", r["text"])))  # 기사 데이터(JSON)까지 든 페이지 전체 글
        rec["where"] = where
        if len(page) < 300:
            rec["error"] = "본문이 거의 없음(정직한 UA에 빈 쪽 — 대조 못 함)"
        for tok in toks:
            hit = next((v for v in variants(tok) if v in text), None)
            hit2 = None if hit else next((v for v in variants(tok) if v in page), None)
            rec["numbers"].append({"n": tok, "found": bool(hit or hit2), "as": hit or hit2, "where": "본문 칸" if hit else ("페이지 전체(눈 확인 필요)" if hit2 else None)})
        out.append(rec)
    res = {"run": run, "rows": out}
    (d / "numbers.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    nums = [n for x in out for n in x["numbers"]]
    miss = [(x["row"], n["n"]) for x in out for n in x["numbers"] if not n["found"]]
    err = [(x["row"], x["error"]) for x in out if x.get("error")]
    loose = [(x["row"], n["n"]) for x in out for n in x["numbers"] if n.get("where", "").startswith("페이지")]
    print(f"{run}: 요약 숫자 {len(nums)}개 · 본문 칸에 있음 {sum(1 for n in nums if n.get('where') == '본문 칸')} · 페이지 전체에만 {len(loose)} {loose} · 못 찾음 {len(miss)} {miss} · 대조 못 함 {err}")


if __name__ == "__main__":
    for run in sys.argv[1:]:
        check(run)
