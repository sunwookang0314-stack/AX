"""3화 측정 모으기: runs/<회>/_sent.json·check.json → runs/summary.json. 결과를 고르지 않는다 — 돌린 회 전부.

    python -I -X utf8 ax/episodes/2026-11-22-news-scrap/summarize.py

- 합계는 (지시, 모드) 묶음별로 따로 낸다. 지시가 다른 시험(r00)과 채팅 표를 같은 지시 태스크와 한 숫자로 섞지 않는다(11-23 빈틈 점검).
- 계획 파일(runs/plan_*.json)에 적힌 회가 폴더에 없거나 check.json이 없으면 '실행 안 됨/대조 안 됨'으로 센다 — 말없이 빼지 않는다.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

EP = Path(__file__).resolve().parent
RUNS = EP / "runs"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main():
    planned = []
    for pf in sorted(RUNS.glob("plan_*.json")):
        planned += [r["id"] for r in (load(pf) or {}).get("runs", [])]
    dirs = sorted(p for p in RUNS.iterdir() if p.is_dir())
    per, groups = [], defaultdict(Counter)
    for d in dirs:
        s = load(d / "_sent.json") or {}
        c = load(d / "check.json")
        rec = {"run": d.name, "mode": s.get("mode") or ("채팅" if d.name.startswith("chat") else "태스크"),
               "prompt_kind": s.get("prompt_kind") or "?", "sent_at": s.get("sent_at"), "sec": s.get("sec"),
               "hand_needed": s.get("hand_needed"), "error": s.get("error"), "note": s.get("note")}
        if c is None:
            rec["state"] = "대조 안 됨" if not s.get("error") else "실행 실패"
            per.append(rec)
            continue
        rows = c.get("rows", [])
        rec.update({"state": "대조함", "rows": len(rows),
                    "opens": sum(1 for x in rows if x.get("status") == 200),
                    "title_same": sum(1 for x in rows if x.get("title_same")),
                    "today": sum(1 for x in rows if x.get("today")),
                    "open_steps": (c.get("made") or {}).get("open_steps"),
                    "time": dict(Counter(x.get("time_verdict") for x in rows))})
        per.append(rec)
        g = groups[f"{rec['prompt_kind']} · {rec['mode']}"]
        g.update({"회": 1, "기사": len(rows), "열림": rec["opens"], "제목 같음": rec["title_same"], "오늘 기사": rec["today"]})
        g.update({f"시각 {k}": v for k, v in rec["time"].items()})
        if rec["sec"] is not None:
            g["초 합"] += rec["sec"]
    urls = defaultdict(list)
    for d in dirs:
        for x in load(d / "rows.json") or []:
            urls[x.get("url")].append(d.name)
    missing = [r for r in planned if r not in {d.name for d in dirs}]
    out = {"runs": per, "groups": {k: dict(v) for k, v in groups.items()},
           "planned": planned, "planned_missing": missing,
           "distinct_articles": len(urls), "repeated_articles": {u: r for u, r in urls.items() if len(r) > 1}}
    (RUNS / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in per:
        print(f"{r['run']:9} {r['mode']:3} {r['prompt_kind']:12} {r['state']:5} {str(r.get('sec') or '-'):>6}초 손 {r.get('hand_needed') if r.get('hand_needed') is not None else '-'}"
              + (f" · 기사 {r['rows']} 열림 {r['opens']} 제목 {r['title_same']} 오늘 {r['today']} · 열람 {r['open_steps']} · {r['time']}" if r["state"] == "대조함" else ""))
    for k, v in out["groups"].items():
        print("묶음", k, dict(v))
    print("계획", len(planned), "· 계획했는데 없는 회", missing, "· 서로 다른 기사", out["distinct_articles"])


if __name__ == "__main__":
    main()
