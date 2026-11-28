// ==TDC-PARSE== 한국어 마감 판독기 + 마감 추정 + 연결 찾기 낱말 (클로드 없이 코드로 돈다)
const P2 = (n) => String(n).padStart(2, "0");
const YMD = (d) => `${d.getFullYear()}-${P2(d.getMonth() + 1)}-${P2(d.getDate())}`;
const KDAYS = "일월화수목금토";
function dayAt(base, k) { const d = new Date(base.getFullYear(), base.getMonth(), base.getDate()); d.setDate(d.getDate() + k); return d; }
function fixYear(y, m, d, now) {                     // 연도 없는 날짜: 30일 넘게 지난 날이면 내년
  let t = new Date(y, m - 1, d);
  if (t.getMonth() !== m - 1) return null;
  if ((dayAt(now, 0) - t) / 86400000 > 30) t = new Date(y + 1, m - 1, d);
  return t;
}
function weekdayOf(now, wd, weeks) {                 // weeks: null=다가오는, 0=이번 주, 1=다음 주, 2=다다음 주 (월요일 시작)
  const today = now.getDay();
  if (weeks === null) return dayAt(now, (wd - today + 7) % 7);
  const mon = dayAt(now, -((today + 6) % 7));
  return dayAt(mon, ((wd + 6) % 7) + 7 * weeks);
}
export function parseKo(raw, now = new Date()) {
  let s = ` ${String(raw || "").normalize("NFC")} `;
  let date = null, h = null, mi = 0, timeWord = false, explicitTime = false;
  const cut = (re, fn) => { s = s.replace(re, (...m) => { const r = fn(...m); return r === false ? m[0] : " "; }); };
  const setDate = (d) => { if (d && !date) { date = d; return true; } return false; };
  // 상대 시간: 2시간 뒤, 30분 뒤
  cut(/(\d+)\s*(시간|분)\s*(뒤|후|안에|내로|이내)/g, (_, n, u) => {
    if (date || h !== null) return false;
    const t = new Date(now.getTime() + (+n) * (u === "시간" ? 3600000 : 60000));
    date = dayAt(t, 0); h = t.getHours(); mi = t.getMinutes(); explicitTime = true; return true;
  });
  // 날짜
  cut(/(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})\s*일?/g, (_, y, m, d) => setDate(new Date(+y, +m - 1, +d)));
  cut(/(\d{1,2})\s*월\s*(\d{1,2})\s*일?(\s*\([월화수목금토일]\))?/g, (_, m, d) => setDate(fixYear(now.getFullYear(), +m, +d, now)));
  cut(/(?<![\w.:/\\])(\d{1,2})\s*[/.]\s*(\d{1,2})(?![\d:.%])\s*일?(\s*\([월화수목금토일]\))?/g, (_, m, d) => (+m >= 1 && +m <= 12 && +d >= 1 && +d <= 31) ? setDate(fixYear(now.getFullYear(), +m, +d, now)) : false);
  cut(/다음\s*달\s*(\d{1,2})\s*일/g, (_, d) => setDate(new Date(now.getFullYear(), now.getMonth() + 1, +d)));
  cut(/(\d+)\s*(일|주)\s*(뒤|후|안에|내로|이내)/g, (_, n, u) => setDate(dayAt(now, (+n) * (u === "주" ? 7 : 1))));
  cut(/(다다음\s*주|다음\s*주|담주|차주|이번\s*주|금주)?\s*([월화수목금토일])요일/g, (_, w, d) => {
    const weeks = !w ? null : /다다음/.test(w) ? 2 : /다음|담주|차주/.test(w) ? 1 : 0;
    let t = weekdayOf(now, KDAYS.indexOf(d), weeks);
    if (weeks === 0 && t < dayAt(now, 0)) t = dayAt(t, 7);
    return setDate(t);
  });
  cut(/(?<![\d월/.])(\d{1,2})\s*일(?!\s*(뒤|후|전|간|째|동안|이내|안에))/g, (_, d) => {
    if (+d < 1 || +d > 31) return false;
    let t = new Date(now.getFullYear(), now.getMonth(), +d);
    if (t < dayAt(now, 0)) t = new Date(now.getFullYear(), now.getMonth() + 1, +d);
    return setDate(t);
  });
  cut(/(오늘|금일|당일)/g, () => setDate(dayAt(now, 0)));
  cut(/(내일|낼)/g, () => setDate(dayAt(now, 1)));
  cut(/모레/g, () => setDate(dayAt(now, 2)));
  cut(/글피/g, () => setDate(dayAt(now, 3)));
  cut(/(이번\s*)?주말/g, () => setDate(weekdayOf(now, 6, null)));
  cut(/다음\s*주(\s*까지|\s*중)?/g, () => setDate(weekdayOf(now, 5, 1)));
  cut(/(이번\s*주|금주)(\s*까지|\s*중|\s*안에)?/g, () => setDate(now.getDay() >= 1 && now.getDay() <= 5 ? weekdayOf(now, 5, 0) : weekdayOf(now, 0, null)));
  cut(/(이번\s*달\s*)?월말/g, () => setDate(new Date(now.getFullYear(), now.getMonth() + 1, 0)));
  cut(/연말/g, () => setDate(new Date(now.getFullYear(), 11, 31)));
  // 시각
  cut(/(오전|오후|아침|점심|저녁|밤|새벽|낮)?\s*(\d{1,2})\s*시(?!간)\s*(반|(\d{1,2})\s*분)?/g, (_, p, hh, half, mm) => {
    if (h !== null) return false;
    let x = +hh; if (x > 24) return false;
    mi = half === "반" ? 30 : mm ? Math.min(59, +mm) : 0;
    if (p && /오후|저녁|밤|낮/.test(p) && x < 12) x += 12;
    if (p && /오전|아침|새벽/.test(p) && x === 12) x = 0;
    if (!p && x >= 1 && x <= 8) x += 12;            // 오전·오후 없는 1~8시 = 오후(일하는 시간대)
    if (x === 24) { x = 23; mi = 59; }
    h = x; explicitTime = !!p; return true;
  });
  cut(/(?<![\d.])([01]?\d|2[0-3])\s*:\s*([0-5]\d)(?!\d)/g, (_, hh, mm) => { if (h !== null) return false; h = +hh; mi = +mm; explicitTime = true; return true; });
  cut(/정오|점심\s*(전|까지)/g, () => { if (h !== null) return false; h = 12; mi = 0; timeWord = true; return true; });
  cut(/자정/g, () => { if (h !== null) return false; h = 23; mi = 59; timeWord = true; return true; });
  cut(/퇴근\s*(전|까지)?/g, () => { if (h !== null) return false; h = 18; mi = 0; timeWord = true; return true; });
  // 남은 말: 마감 꼬리말·급함 표시 빼기
  s = s.replace(/[,·(){}\[\]~]+/g, " ").replace(/\s+/g, " ");
  for (let i = 0; i < 2; i++) s = s.replace(/(^|\s)(에|에는|엔|까지|전까지|전에|전|안에|안|중으로|중에|중|내로|마감|이내|부터|쯤|날|급함|급하게|급한|당장|지금|빨리|asap)(?=\s|$)/gi, " ");
  s = s.replace(/(까지|전까지)(?=\s|$)/g, "").replace(/\s+/g, " ").trim();
  const title = s || String(raw || "").trim();
  const hard = /(제출|신청|마감|접수|시험|발표|면접|미팅|회의|약속|결제|납부|등록|계약|심사|공모|예약)/.test(raw);
  const urgentWord = /(급함|급하게|급한|당장|지금|asap|빨리|오늘\s*중)/i.test(raw);
  let guess = false;
  if (h !== null && !date) {                          // 시각만 있으면: 아직 안 지났으면 오늘, 지났으면 내일
    const t = dayAt(now, 0); t.setHours(h, mi);
    if (!explicitTime && !timeWord && h < 12 && t < now) h += 12;
    const t2 = dayAt(now, 0); t2.setHours(h, mi);
    date = t2 < now ? dayAt(now, 1) : dayAt(now, 0);
  }
  if (h !== null && date && !explicitTime && !timeWord && h < 12) {   // 오늘 날짜인데 이미 지난 오전 시각이면 오후로
    const t = new Date(date); t.setHours(h, mi); if (YMD(date) === YMD(now) && t < now) h += 12;
  }
  if (!date) { guess = true; date = urgentWord ? dayAt(now, 0) : dayAt(now, hard ? 3 : 2); }
  return { title, due: YMD(date), dueTime: h !== null ? `${P2(Math.min(h, 23))}:${P2(mi)}` : null, hard, guess };
}
// 연결 찾기 낱말: 조사·흔한 동사 빼고 2글자 이상
const STOPW = new Set("정리 하기 작성 채우기 만들기 보내기 확인 준비 처리 수정 업로드 올리기 보기 읽기 쓰기 검토 제출 신청 파일 문서 관련 오늘 내일 해야 할일 하고 하는 해서 다시 마무리 끝내기 마감 보완 진행 시작 완료".split(" "));
export function keywords(title) {
  return [...new Set(String(title || "").normalize("NFC").split(/[\s,./·_\-()]+/)
    .map((w) => w.replace(/(을|를|이|가|은|는|의|에|에서|로|으로|와|과|도|만|까지|하기|하고)$/, ""))
    .filter((w) => w.length >= 2 && !STOPW.has(w) && !/^\d+$/.test(w)))].slice(0, 6);
}
// 이름 점수: 한글 3글자 이상 3점·2글자 1.5점, 영어·숫자는 단어 단위로 2점, 낱말을 다 맞히면 +1
export function nameScore(name, keys) {
  const low = String(name || "").normalize("NFC").toLowerCase(), flat = low.replace(/[\s_\-.]+/g, "");
  let s = 0, hit = 0;
  for (const k of keys) {
    const kk = k.toLowerCase(), ascii = /^[a-z0-9]+$/.test(kk);
    const ok = ascii ? new RegExp(`(^|[^a-z0-9])${kk}([^a-z0-9]|$)`).test(low) : flat.includes(kk.replace(/[\s_\-.]+/g, ""));
    if (ok) { hit++; s += ascii ? 2 : kk.length >= 3 ? 3 : 1.5; }
  }
  if (hit && hit === keys.length) s += 1;
  return s;
}
export const SERVICES = [
  [/스튜디오|studio|유튜브|youtube/i, "https://studio.youtube.com", "YouTube Studio"],
  [/지메일|gmail|메일함/i, "https://mail.google.com", "Gmail"],
  [/노션|notion/i, "https://www.notion.so", "Notion"],
  [/캘린더|calendar/i, "https://calendar.google.com", "Google 캘린더"],
  [/드라이브|drive/i, "https://drive.google.com", "Google 드라이브"],
  [/깃허브|github/i, "https://github.com", "GitHub"],
  [/피그마|figma/i, "https://www.figma.com", "Figma"],
  [/클로드|claude/i, "https://claude.ai", "Claude"]];
// ==/TDC-PARSE==
