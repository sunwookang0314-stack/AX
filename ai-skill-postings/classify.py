"""1화 AI 분류: 키워드 걸린 공고(data/count.json)를 AI가 "지원자에게 AI를 요구하나"로 나눈다. 규칙은 topic.md '세는 규칙'.

  --sheet  강선우 정답 시트(data/label.md 읽기용 + data/label.csv 'id'·'정답' 칸) — AI 답은 넣지 않는다(정지점 ③ 블라인드)
  (없음)   AI 분류 → data/ai.csv('id'·'AI'·'근거'), data/classify.json(모델·지시문·원답). 결과는 화면에 찍지 않는다(강선우가 정답 붙이기 전).

AI는 Claude 구독(claude -p --safe-mode: CLAUDE.md·훅·플러그인·MCP 끔, 도구 없음, 세션 저장 안 함). 공고마다 따로 묻는다.
python -I ax/episodes/2026-11-11-ai-skill-postings/classify.py [--sheet]
"""
import csv, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
sys.stdout.reconfigure(encoding="utf-8")
MODEL = "claude-sonnet-5-5"
NAMES = {"recrutPbancTtl": "제목", "aplyQlfcCn": "응시자격", "prefCn": "우대", "prefCondCn": "우대조건",
         "scrnprcdrMthdExpln": "전형방법", "disqlfcRsn": "결격사유", "ncsCdNmLst": "NCS 직무명"}
# 2번째 지시문(11-11). 1번째(요구/언급만 두 칸)는 정답을 붙이다 강선우가 "AI 전공 자리와 일반 직무의 AI 활용이 한 칸에 섞인다"를
# 찾아 바꿨다(decision.md). 1번째 결과는 data/run1_*로 남겼다 — 지우지 않는다.
LABELS = ("AI 활용 요구", "AI 전문 채용", "언급만")
RULE = """기준 질문: AI가 그 자리의 본업인가, 아니면 다른 일을 하는 자리에서 AI를 쓰는 능력을 요구하나?
- AI 활용 요구: 본업은 따로 있는 자리인데, 자격요건(응시자격)·우대사항·담당업무에 AI를 쓰는 능력·경험·자격증이 적혀 있다.
- AI 전문 채용: AI가 그 자리의 본업이다 — AI 개발·연구·교육, AI 사업 기획·관리, AI 분야 전공자를 뽑는 자리. 제목에 적힌 채용 분야·직무는 담당업무로 본다.
- 언급만: 기관 소개·사업 설명·복리후생·교육 안내에만 나온다. 전형에서 AI 면접·AI 역량검사를 본다(지원자를 평가하는 도구일 뿐 AI 쓰는 능력을 요구하는 게 아니다). 키워드가 다른 말의 일부다."""
SYSTEM = f"""너는 채용공고 분류기다. 사용자가 한국 공공기관 채용공고 한 건의 칸(제목·응시자격·우대·우대조건·전형방법·결격사유·NCS 직무명)을 준다.
{RULE}
셋 중 하나만 고른다. 답은 JSON 한 줄로만 쓴다: {{"label": "AI 활용 요구" 또는 "AI 전문 채용" 또는 "언급만", "why": "판단 근거가 된 공고 속 구절(그대로 옮김)"}}"""


def hits():
    c = json.loads((DATA / "count.json").read_text(encoding="utf-8"))
    want = {h["sn"] for h in c["hits"]}
    rows = [json.loads(l) for l in open(DATA / "postings.jsonl", encoding="utf-8")]
    return [r for r in rows if r["sn"] in want]


def text(p):
    return "\n\n".join(f"[{NAMES[k]}]\n{v.strip() or '(없음)'}" for k, v in p["fields"].items())


def sheet(ps):
    md = ["# 1화 정답 시트 — AI 답을 보기 전에 붙인다(정지점 ③)", "",
          "공고마다 아래 기준으로 **AI 활용 요구** · **AI 전문 채용** · **언급만** 중 하나를 `data/label.csv`의 `정답` 칸에 적고 저장한다(엑셀 그대로 저장해도 된다).", "",
          RULE, "", "AI도 이 기준 글과 아래와 같은 칸만 본다.", ""]
    for i, p in enumerate(ps, 1):
        md += [f"## {i}. id {p['sn']} · {p['inst']}", "", text(p), ""]
    (DATA / "label.md").write_text("\n".join(md), encoding="utf-8")
    with open(DATA / "label.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "기관", "제목", "정답"])
        for p in ps:
            w.writerow([p["sn"], p["inst"], p["fields"]["recrutPbancTtl"], ""])
    print(f"정답 시트 {len(ps)}건: data/label.md(읽기) · data/label.csv(정답 칸)")


def ask(p):
    cmd = [shutil.which("claude") or "claude", "-p", "--safe-mode", "--model", MODEL, "--tools", "", "--no-session-persistence",
           "--output-format", "json", "--system-prompt", SYSTEM]
    for _ in range(2):
        r = subprocess.run(cmd, input=text(p), capture_output=True, text=True, encoding="utf-8", timeout=300, cwd=DATA)
        try:
            out = json.loads(r.stdout)
            m = re.search(r"\{.*\}", out.get("result") or "", re.S)
            ans = json.loads(m.group(0)) if m else {}
        except ValueError:
            out, ans = {"stdout": r.stdout[-500:], "stderr": r.stderr[-500:]}, {}
        if ans.get("label") in LABELS:
            return ans, out
    raise RuntimeError(f"{p['sn']}: 답을 못 읽었다 — {str(out)[:300]}")


def main():
    ps = hits()
    if "--sheet" in sys.argv:
        return sheet(ps)
    rec = {"run": 2, "model": MODEL, "system": SYSTEM, "system_sha256": hashlib.sha256(SYSTEM.encode()).hexdigest(), "items": []}
    for p in ps:
        ans, out = ask(p)
        rec["items"].append({"id": p["sn"], "label": ans["label"], "why": ans.get("why", ""),
                             "models": sorted((out.get("modelUsage") or {}).keys()), "api_equiv_usd": out.get("total_cost_usd")})
    with open(DATA / "ai.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "AI", "근거"])
        for x in rec["items"]:
            w.writerow([x["id"], x["label"], x["why"]])
    (DATA / "classify.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"AI 분류 {len(rec['items'])}건 끝(결과는 정답을 붙인 뒤에 연다) · 모델 {sorted({m for x in rec['items'] for m in x['models']})}")


if __name__ == "__main__":
    main()
