// 판독기 블록을 today.html에 꽂고(시험한 원본 그대로), 시험용 하네스를 만든다
import fs from "node:fs";
const S = new URL("./", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const APP = S + "../";
const src = fs.readFileSync(S + "tdc_parse.mjs", "utf8");
const block = src.slice(src.indexOf("// ==TDC-PARSE=="), src.indexOf("// ==/TDC-PARSE==") + "// ==/TDC-PARSE==".length).replace(/^export /gm, "");
let html = fs.readFileSync(APP + "today.html", "utf8");
const a = html.indexOf("// ==TDC-PARSE=="), b = html.indexOf("// ==/TDC-PARSE==");
if (a >= 0 && b > a) html = html.slice(0, a) + block + html.slice(b + "// ==/TDC-PARSE==".length);
else {
  const anchor = html.indexOf("\n", html.indexOf("const nowMin = "));
  if (anchor < 0) throw new Error("nowMin 줄 없음");
  html = html.slice(0, anchor + 1) + block + "\n" + html.slice(anchor + 1);
}
fs.writeFileSync(APP + "today.html", html);
const mock = fs.readFileSync(S + "tdc_mock.js", "utf8");
fs.writeFileSync(APP + "_harness.html", `<!doctype html><html lang=ko><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><script>\n${mock}\n</script></head><body>${html}</body></html>`);
console.log("ok", html.length, "bytes; block", block.length);
