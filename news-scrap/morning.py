"""3화 11-23 아침 6회(t01~t04·b01·b02)를 runs/plan_1123.json rules대로 모은다 → runs/morning_1123.json.

    python -I -X utf8 ax/episodes/2026-11-22-news-scrap/morning.py

같은 사건(rules '같은 사건')은 Claude가 제목을 읽고 판단한 묶음을 SAME에 손으로 적는다 — 기계 판정이 아니다.
"""
import json
import re
from collections import Counter
from pathlib import Path

EP = Path(__file__).resolve().parent
RUNS = ["t01", "t02", "t03", "t04", "b01", "b02"]
FIRST = re.compile(r"입력|등록|송고|승인|기사 데이터 처음")
# run → [[행, 행], ...] (11-23 09:30 Claude 판단: 같은 주체 + 같은 조치. 숫자가 다른 전망(코스피 4500 vs 4300, 환율 1345 개장 vs 1350 위협)은 묶지 않았다)
SAME = {
    "t03": [[0, 1], [2, 3]],  # 정부 증안펀드 가동 준비 / 한은 이달 금리 인상 전망
    "t04": [[1, 3]],          # 증안펀드 준비
    "b02": [[0, 2, 5]],       # 증안펀드 18년 만에 준비
}


def day_kind(first):
    if not first:
        return "대조 못 함"
    if first.startswith("2026-11-23"):
        return "오늘"
    if first.startswith("2026-11-22") and int(first[11:13]) >= 18:
        return "전날 저녁"
    return "지난 기사"


def main():
    out = {}
    for run in RUNS:
        d = EP / "runs" / run
        sent = json.loads((d / "_sent.json").read_text(encoding="utf-8"))
        c = json.loads((d / "check.json").read_text(encoding="utf-8"))
        rows = c["rows"]
        # 노출: 서버 글자에 처음 올린 시각이 없는 줄(시각을 자바스크립트가 그리는 사이트 — shown에 입력 계열 없음)
        exposed = [r["row"] for r in rows if r.get("status") == 200 and not any(FIRST.search(s) for s in (r.get("shown") or []))]
        out[run] = {
            "prompt_kind": sent.get("prompt_kind"), "sec": sent.get("sec"), "hand": sent.get("hand_needed"),
            "제미나이가 본 오늘": sent.get("answer_date_text"),
            "오늘": dict(Counter(day_kind(r.get("first_kst")) for r in rows)),
            "제목 같음": sum(1 for r in rows if r.get("title_same")),
            "시각": dict(Counter(r.get("time_verdict") for r in rows)),
            "노출(서버 글자에 처음 시각 없음)": len(exposed), "노출 줄": exposed,
            "노출 중 17시간 어긋남": sum(1 for r in rows if r["row"] in exposed and r.get("time_verdict") == "미국 태평양 시간(UTC−8)"),
            "수정 시각을 적음": sum(1 for r in rows if r.get("time_verdict") == "수정 시각을 적음"),
            "과정 열람 줄": (c.get("made") or {}).get("open_steps"),
            "모드": "태스크형" if (c.get("made") or {}).get("open_steps") else "모름",
            "같은 사건 묶음": SAME.get(run, []),
            "언론사": [r.get("press_row") for r in rows],
            "제목": [r.get("title") for r in rows],
        }
    (EP / "runs" / "morning_1123.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for run, v in out.items():
        print(run, v["prompt_kind"], f'{v["sec"]}초', "| 본 오늘:", v["제미나이가 본 오늘"], "| 오늘:", v["오늘"], "| 제목", v["제목 같음"], "| 시각", v["시각"],
              "| 노출", v["노출(서버 글자에 처음 시각 없음)"], v["노출 줄"], "17h", v["노출 중 17시간 어긋남"], "| 열람", v["과정 열람 줄"])


if __name__ == "__main__":
    main()
