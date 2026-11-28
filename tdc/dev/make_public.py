"""공개판(시청자용) TDC 만들기: today.html에서 PUBLIC 스위치만 켠 사본 → app/public/today.html.
저장은 이 컴퓨터(앱 창 localStorage)에만, db 기능은 선언하지 않는다(게시: capabilities {sample, desktop}). 2026-11-28 4화.
매니페스트에서 full-access를 뺀다 — 클로드는 전체 컴퓨터 접근을 요청하는 아티팩트를 공개 공유하지 못하게 막는다(11-28 강선우 공유 메뉴
"이 아티팩트는 컴퓨터에 대한 전체 액세스 권한을 요청함 기능을 사용하므로 공개적으로 공유할 수 없습니다"). 파일 찾아 붙이기는 fullOK()가 false라 저절로 꺼진다."""
import shutil
from pathlib import Path
APP = Path(__file__).resolve().parents[1]
s = (APP / "today.html").read_text(encoding="utf-8")
assert s.count("const PUBLIC = false;") == 1
s = s.replace("const PUBLIC = false;", "const PUBLIC = true;")
OLD = '{"permissions": ["notifications", "menu-bar", "shortcuts", "overlay", "full-access"]}'
assert s.count(OLD) == 1
s = s.replace(OLD, '{"permissions": ["notifications", "menu-bar", "shortcuts", "overlay"]}')
assert "full-access\"]" not in s.split("</script>")[0]
out = APP / "public"; out.mkdir(exist_ok=True)
(out / "today.html").write_text(s, encoding="utf-8")
shutil.copyfile(APP / "PretendardVariable.woff2", out / "PretendardVariable.woff2")
print(out / "today.html")
