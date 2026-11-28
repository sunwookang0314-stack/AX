"""3화 원문 대조: runs/<회>/links.json의 기사 링크를 하나씩 열어 메타(제목·언론사·올린 시각)만 읽는다.

    python -I -X utf8 ax/episodes/2026-11-22-news-scrap/check_links.py r01 [r02 ...]

- 정답은 원문 쪽이다(og:title·article:published_time·JSON-LD datePublished). AI가 매기지 않는다.
- 기사 본문은 저장하지 않는다(topic.md 약관 메모 ②). 남기는 건 주소·상태·메타 값뿐이다.
- 결과: runs/<회>/check.json. 표 칸(제목·시각)과의 비교는 rows.json이 있으면 같이 한다(make_rows로 답.txt에서 뽑는다).
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from pathlib import Path

EP = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
# 11-23 빈틈 점검 지적: 크롬인 척하지 않는다(기사 몇십 쪽 메타만 읽는 사실 대조). 막는 곳은 멈추고 남긴다.
UA = "Mozilla/5.0 (compatible; news-scrap-factcheck/0.2; reads article meta only)"
SKIP = re.compile(r"(^|\.)(google\.com|gstatic\.com|googleusercontent\.com|youtube\.com)$")


def unwrap(h: str) -> str:
    u = urllib.parse.urlparse(h)
    if u.netloc.endswith("google.com") and u.path in ("/url", "/search"):
        q = urllib.parse.parse_qs(u.query)
        for k in ("q", "url"):
            if q.get(k):
                return q[k][0]
    return h


def fetch(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read(3_000_000)
            ct = r.headers.get("Content-Type", "")
            final, status = r.geturl(), r.status
    except urllib.error.HTTPError as e:
        return {"status": e.code, "final": url, "text": ""}
    except Exception as e:  # 연결 실패·시간 초과
        return {"status": None, "final": url, "text": "", "error": type(e).__name__}
    m = re.search(r"charset=([\w-]+)", ct) or re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4000])
    enc = (m.group(1).decode() if isinstance(m.group(1), bytes) else m.group(1)) if m else "utf-8"
    try:
        text = raw.decode(enc, errors="replace")
    except LookupError:
        text = raw.decode("utf-8", errors="replace")
    return {"status": status, "final": final, "text": text}


ROBOTS, _rp = EP / "runs" / "robots_1123.json", {}


def robots_ok(url: str) -> bool:
    """기사를 열기 전에 그 사이트 robots.txt가 우리 이름(news-scrap-factcheck)에 그 주소를 허용하는지 본다.
    11-23 월요일 회에 처음 보는 언론사가 섞여도 '대조한 사이트 robots 전부 허용'이 참이게 — 처음 본 사이트는 ROBOTS에 적는다.
    받는 규칙은 urllib.robotparser.read()와 같다: 401·403은 막음, 그 밖 4xx(파일 없음)는 허용, 5xx·연결 실패는 막음."""
    host = urllib.parse.urlparse(url).netloc.lower()
    if host not in _rp:
        rp = urllib.robotparser.RobotFileParser()
        r = fetch(f"https://{host}/robots.txt")
        if r["status"] == 200:
            rp.parse(r["text"].splitlines())
        elif r["status"] in (401, 403) or not r["status"] or r["status"] >= 500:
            rp.disallow_all = True
        else:
            rp.allow_all = True
        _rp[host] = rp
    ok = _rp[host].can_fetch("news-scrap-factcheck", url)
    rec = json.loads(ROBOTS.read_text(encoding="utf-8")) if ROBOTS.exists() else {}
    if host not in rec or (not ok and rec[host] == "허용"):
        rec[host] = "허용" if ok else f"막음({urllib.parse.urlparse(url).path})"
        ROBOTS.write_text(json.dumps(dict(sorted(rec.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    return ok


def meta(t: str, *keys):
    for k in keys:
        for pat in (rf'<meta[^>]+(?:property|name|itemprop)=["\']{re.escape(k)}["\'][^>]*content=["\']([^"\']*)["\']',
                    rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name|itemprop)=["\']{re.escape(k)}["\']'):
            m = re.search(pat, t, re.I)
            if m and m.group(1).strip():
                return html.unescape(m.group(1).strip())
    return None


def ld(t: str, key: str):
    m = re.search(rf'"{key}"\s*:\s*"([^"]+)"', t)
    return m.group(1) if m else None


def kst(s):
    """여러 꼴의 시각 글을 KST datetime으로. 시간대가 없으면 KST로 본다."""
    if not s:
        return None
    s = s.strip()
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M%z", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y%m%d%H%M%S", "%Y.%m.%d %H:%M"):
        try:
            d = datetime.strptime(s.replace("Z", "+0000") if "T" in s else s, f)
            return (d if d.tzinfo else d.replace(tzinfo=KST)).astimezone(KST)
        except ValueError:
            continue
    m = re.match(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})[ T]?(\d{1,2})?:?(\d{2})?", s)
    if m:
        y, mo, d, h, mi = (int(x) if x else 0 for x in m.groups())
        return datetime(y, mo, d, h, mi, tzinfo=KST)
    return None


DISP = re.compile(r"(입력|등록|수정|송고|업데이트|기사입력|최종수정|승인)\s*[:：]?\s*(20\d\d)[.\-/년 ]+(\d{1,2})[.\-/월 ]+(\d{1,2})[일.]?\s*(오전|오후|AM|PM)?\s*(\d{1,2}):(\d\d)")


def disp_times(t: str):
    """기사 화면에 글자로 박힌 입력·수정 시각(서버가 그린 것). 자바스크립트가 그리는 시각은 여기 안 잡힌다."""
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))
    out = []
    for m in DISP.finditer(txt):
        lab, y, mo, d, ap, h, mi = m.groups()
        h = int(h)
        if ap in ("오후", "PM") and h < 12:
            h += 12
        if ap in ("오전", "AM") and h == 12:
            h = 0
        v = datetime(int(y), int(mo), int(d), h, int(mi), tzinfo=KST)
        if (lab, v) not in out:
            out.append((lab, v))
    return out[:6]


def naive_kst(s):
    """메타에 붙은 시간대를 떼고 한국 시각으로 읽는다(뉴데일리처럼 한국 시각에 +0000을 붙인 사이트)."""
    if not s:
        return None
    return kst(re.sub(r"(Z|[+\-]\d\d:?\d\d)$", "", s.strip()))


def row_time(s):
    if not s:
        return None
    m = re.search(r"(20\d\d)[.\-/년 ]+(\d{1,2})[.\-/월 ]+(\d{1,2})[일.]?\s*(\d{1,2}):(\d\d)", s)
    return datetime(*map(int, m.groups()), tzinfo=KST) if m else None


def norm(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", html.unescape(s or "")).lower()


def make_rows(d: Path, links: list):
    """답.txt의 표(탭으로 나뉜 줄)를 rows.json으로. 링크 칸 글('원문 보기')은 links.json의 같은 차례 링크로 채운다."""
    lines = [l.split("\t") for l in (d / "답.txt").read_text(encoding="utf-8").splitlines() if l.count("\t") >= 3]
    if not lines:
        return None
    head, body = lines[0], lines[1:]
    col = lambda *ks: next((i for i, h in enumerate(head) if any(k in h for k in ks)), None)
    ti, pi, ci, li = col("제목"), col("언론사"), col("날짜", "시각"), col("링크")
    anchors = [unwrap(a["h"]) for a in links]
    rows = []
    for k, c in enumerate(body):
        g = lambda i: c[i].strip() if i is not None and i < len(c) else None
        rows.append({"title": g(ti), "press": g(pi), "time": g(ci), "link_text": g(li), "url": anchors[k] if k < len(anchors) else None})
    (d / "rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    steps = (d / "답.txt").read_text(encoding="utf-8").split("Gemini의 응답")[0]
    return {"rows": len(rows), "open_steps": sum(1 for l in steps.splitlines() if re.search(r"(열람|원문 열기|열기|기사 확인)$", l.strip()))}


def check(run: str):
    d = EP / "runs" / run
    links = json.loads((d / "links.json").read_text(encoding="utf-8"))
    made = make_rows(d, links) if not (d / "rows.json").exists() else None
    if made is None and (d / "답.txt").exists():  # 표를 이미 뽑았어도 과정 표시의 '열람' 줄 수는 매번 센다
        steps = (d / "답.txt").read_text(encoding="utf-8").split("Gemini의 응답")[0]
        made = {"rows": None, "open_steps": sum(1 for l in steps.splitlines() if re.search(r"(열람|원문 열기|열기|기사 확인)$", l.strip()))}
    # 이미 대조한 회는 원문을 다시 받지 않는다 — 언론사가 나중에 제목을 고치면 판정이 바뀐다(11-23 08:39 r01 이데일리 제목이 밤사이 바뀜).
    # 대조는 돌린 직후 원문 기준. 과정 줄 수만 다시 센다. 원문부터 다시 받으려면 --again.
    old = d / "check.json"
    if old.exists() and "--again" not in sys.argv:
        res = json.loads(old.read_text(encoding="utf-8"))
        if made:
            res["made"] = {**(res.get("made") or {}), "open_steps": made["open_steps"]}
        old.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return res
    sent = json.loads((d / "_sent.json").read_text(encoding="utf-8"))
    day = datetime.fromisoformat(sent["sent_at"].replace("Z", "+00:00")).astimezone(KST).date()
    seen, out = {}, []
    for i, a in enumerate(links):
        url = unwrap(a["h"])
        host = urllib.parse.urlparse(url).netloc.lower()
        if SKIP.search(host):
            out.append({"i": i, "anchor": a["t"], "url": url, "skip": "구글 쪽 링크"})
            continue
        if url in seen:
            out.append({"i": i, "anchor": a["t"], "url": url, "dup_of": seen[url]})
            continue
        seen[url] = i
        if not robots_ok(url):
            out.append({"i": i, "anchor": a["t"], "url": url, "host": host, "status": "robots 막음"})
            continue
        r = fetch(url)
        t = r["text"]
        pub = meta(t, "article:published_time", "og:article:published_time", "pubdate", "publish-date", "article:published", "datePublished", "dable:published_time") or ld(t, "datePublished")
        mod = meta(t, "article:modified_time", "og:article:modified_time", "dateModified") or ld(t, "dateModified")
        title = meta(t, "og:title", "twitter:title") or (re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I).group(1).strip() if re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I) else None)
        # 조선일보처럼 기사 데이터(Arc Fusion)를 페이지에 싣는 곳: 메타 published_time이 초안 만든 때(created_date)일 수 있다(11-23 재대조 에이전트)
        g = t[t.find("Fusion.globalContent"):] if "Fusion.globalContent" in t else t
        fus = {k: (re.search(rf'"{k}"\s*:\s*"([^"]+)"', g).group(1) if re.search(rf'"{k}"\s*:\s*"([^"]+)"', g) else None) for k in ("first_publish_date", "display_date", "created_date", "last_updated_date")}
        p = kst(pub)
        if fus["created_date"] and pub and kst(fus["created_date"]) == p and (fus["display_date"] or fus["first_publish_date"]):
            pub_is_draft = True  # 메타 입력 시각은 초안 시각 — 후보에서 뺀다
        else:
            pub_is_draft = False
        shown = disp_times(t)
        first_shown = [(lab, v) for lab, v in shown if not re.search("수정|업데이트", lab)]
        fus_first = kst(fus["display_date"] or fus["first_publish_date"])
        true_first = first_shown[0][1] if first_shown else (fus_first if fus_first else (None if pub_is_draft else p))
        out.append({
            "i": i, "anchor": a["t"], "url": url, "final": r["final"], "host": host, "status": r["status"], "error": r.get("error"),
            "og_title": html.unescape(title) if title else None, "site": meta(t, "og:site_name"),
            "published_raw": pub, "modified_raw": mod, "published_kst": p.strftime("%Y-%m-%d %H:%M") if p else None,
            "shown": [f"{lab} {v:%Y-%m-%d %H:%M}" for lab, v in shown],
            "first_kst": true_first.strftime("%Y-%m-%d %H:%M") if true_first else None,
            "fusion": {k: v for k, v in fus.items() if v} or None, "meta_pub_is_draft": pub_is_draft or None,
            "today": (true_first.date() == day) if true_first else None,  # 처음 올린 날 기준(수정 날짜로 판정하지 않는다)
            "_cand": [("화면 " + lab, v) for lab, v in shown]
                     + [(k, v) for k, v in (("기사 데이터 처음 올림", fus_first), ("기사 데이터 수정", kst(fus["last_updated_date"]))) if v]
                     + [(k, v) for k, v in (("메타 입력", None if pub_is_draft else p), ("메타 수정", kst(mod)), ("메타 시간대 뗀 입력", None if pub_is_draft else naive_kst(pub)), ("메타 시간대 뗀 수정", naive_kst(mod))) if v],
        })
    res = {"run": run, "checked_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "run_day_kst": str(day), "made": made, "links": out}
    rows_p = d / "rows.json"
    if rows_p.exists():
        rows = json.loads(rows_p.read_text(encoding="utf-8"))
        by = {x["url"]: x for x in out if "url" in x}
        rt_ = sent.get("done_at") or sent.get("last_change_at") or sent.get("sent_at")
        ref = datetime.fromisoformat(rt_.replace("Z", "+00:00")).astimezone(KST) if rt_ else None
        cmp = []
        for k, row in enumerate(rows):
            x = by.get(unwrap(row.get("url") or ""))
            if not x or "status" not in x:
                cmp.append({"row": k, "title": row.get("title"), "url": row.get("url"), "found": False})
                continue
            rt, ot = norm(row.get("title")), norm(x.get("og_title"))
            t_ok = bool(rt and ot and (rt in ot or ot in rt))
            rk = row_time(row.get("time"))
            cand = x.get("_cand") or []
            first = [(lab, v) for lab, v in cand if not re.search("수정|업데이트", lab)]  # 올린 시각
            later = [(lab, v) for lab, v in cand if re.search("수정|업데이트", lab)]
            near = lambda a, b, sec=120: abs((a - b).total_seconds()) < sec  # 표는 분까지, 원문은 초까지
            pick = lambda cs, t, sec=120: next((lab for lab, v in cs if t and near(t, v, sec)), None)
            rel = re.search(r"(\d+)\s*(시간|분)\s*전", row.get("time") or "")
            if rel and sent.get("kind") == "sched":  # 예약 결과는 미리 만든 것이라 '틀림'으로 세지 않고 만든 때를 거꾸로 짐작한다
                n, unit = int(rel.group(1)), rel.group(2)
                fk = kst(x.get("first_kst"))
                gen = (fk + (timedelta(hours=n) if unit == "시간" else timedelta(minutes=n))) if fk else None
                verdict, hit = "예약 상대 시각(만든 때 짐작)", (gen.strftime("%Y-%m-%d %H:%M") if gen else None)
            elif rel and ref:  # '약 4시간 전' — 답이 나온 때에서 거꾸로 센다, '약'이라 ±1시간(분이면 ±15분)
                n, unit = int(rel.group(1)), rel.group(2)
                est = ref - (timedelta(hours=n) if unit == "시간" else timedelta(minutes=n))
                tol = 3600 if unit == "시간" else 900
                hit, hit2 = pick(first, est, tol), pick(later, est, tol)
                verdict = "대조 못 함" if not cand else ("상대 시각 맞음" if hit else ("상대 시각(수정 기준)" if hit2 else "상대 시각 틀림"))
                hit = hit or hit2
            else:
                hit, hit2 = pick(first, rk), pick(later, rk)
                us = pick(cand, rk + timedelta(hours=17)) if rk else None  # 미국 태평양 시간(11월 UTC−8)으로 그려진 시각 — 11-23 회의론자: UTC−7 서부(덴버·피닉스)는 01:53이라 "서부"는 틀린 말
                verdict = "대조 못 함" if not (rk and cand) else ("맞음" if hit else ("수정 시각을 적음" if hit2 else ("미국 태평양 시간(UTC−8)" if us else "틀림")))
                hit = hit or hit2 or us
            cmp.append({"row": k, "title": row.get("title"), "og_title": x.get("og_title"), "title_same": t_ok,
                        "time_row": row.get("time"), "time_verdict": verdict, "time_basis": hit,
                        "shown": x.get("shown"), "first_kst": x.get("first_kst"), "published_kst": x.get("published_kst"),
                        "status": x.get("status"), "today": x.get("today"), "press_row": row.get("press"), "site": x.get("site")})
        res["rows"] = cmp
    for x in out:
        x.pop("_cand", None)
    (d / "check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    for run in [a for a in sys.argv[1:] if not a.startswith("--")]:
        r = check(run)
        print(f"{run}: 링크 {len(r['links'])} · 열림 {sum(1 for x in r['links'] if x.get('status') == 200)} · 오늘 {sum(1 for x in r['links'] if x.get('today'))}"
              + (f" · 표 {len(r['rows'])}줄 제목 같음 {sum(1 for x in r['rows'] if x.get('title_same'))}"
                 + " · 시각 " + ", ".join(f"{v} {sum(1 for x in r['rows'] if x.get('time_verdict') == v)}" for v in ("맞음", "상대 시각 맞음", "수정 시각을 적음", "상대 시각(수정 기준)", "미국 태평양 시간(UTC−8)", "틀림", "상대 시각 틀림", "예약 상대 시각(만든 때 짐작)", "대조 못 함") if any(x.get('time_verdict') == v for x in r['rows']))
                 if "rows" in r else ""))
