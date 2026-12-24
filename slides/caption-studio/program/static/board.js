/* 빠진 것 기준 · 악보와 맞춰 보기 · 보내기 전 점검. 서버 engine/check.py와 같은 기준. */

/* 빈칸 채우기 화면은 fill.js */
const LACK = { lyrics: "가사", bible: "성경 본문", page: "내용", sermon: "원고", prayer: "명단" };
function lacks(it) {
  if (it.enabled === false) return "";
  const has = (f) => String(it[f] || "").trim();
  if (it.kind === "lyrics" && it.show === "score" && isFull()) return (it.pics || []).length ? "" : "악보";
  if (LACK[it.kind]) return has("text") ? "" : LACK[it.kind];
  if (it.kind === "picture") return (it.pics || []).length ? "" : "그림";
  if (it.kind === "video") return it.video ? "" : "영상";
  if (it.kind === "title") return has("text") ? "" : "설교 제목";
  if (it.kind === "label" && !has("text") && !it.follow && (it.need || /대표기도|특송|찬양대|성가대|축도|봉독/.test(it.label || ""))) return "이름";
  return "";
}
/* ---------- 악보와 맞춰 보기 ---------- */
let cmp = { id: null, score: "", res: null, busy: false };
const marks = (m) => m.map(([t, bad]) => (bad ? `<mark>${esc(t)}</mark>` : esc(t))).join("");
function openCompare(it) {
  if (!(it.text || "").trim()) { toast("먼저 가사를 넣어 주세요"); return; }
  if (cmp.id !== it.id) cmp = { id: it.id, score: "", res: null, busy: false };
  $("#cmpSheet h3").textContent = "악보와 맞춰 보기"; openSheet("#cmpSheet"); renderCompare();
}
function renderCompare() {
  const it = svc.items.find((x) => x.id === cmp.id), b = $("#cmpBody"), r = cmp.res; if (!it) return;
  b.innerHTML = cmp.busy ? `<div class="working"><div class="spinner"></div><b>악보에서 가사를 읽는 중이에요</b><small>보통 30초에서 1분</small></div>` : !r ? `
    <p class="pane-lead">「${esc(it.title || "찬양")}」 자막이 찬양팀 악보와 같은지 봐요. 띄어쓰기는 보지 않고 다른 글자만 찾아요.</p>
    <div class="drop" id="cmpDrop"><b>악보를 끌어다 놓거나 눌러서 고르세요</b><small>그림이나 PDF · AI가 가사를 읽어요</small></div>
    <div class="group-label">악보나 콘티 가사를 붙여넣어도 돼요(AI 안 씀)</div>
    <textarea class="memo" id="cmpText" rows="6" aria-label="악보 가사">${esc(cmp.score)}</textarea>
    <button class="btn primary big" id="cmpGo" style="margin-top:12px">맞춰 보기</button>` : `
    <div class="note ${r.lines.length ? "" : "good"}">${r.lines.length ? `다른 줄이 ${r.lines.length}개 있어요. 같은 줄은 ${r.same}개예요.` : `자막 ${r.same}줄이 모두 악보와 같아요.`}</div>
    ${r.lines.map((x, i) => `<div class="cmp-row"><div><small>자막</small><p>${marks(x.mine)}</p></div>${x.theirs ? `<div><small>악보</small><p>${marks(x.theirs)}</p></div><button class="btn tool" data-fix="${i}">악보대로 고치기</button>` : `<div><small>악보</small><p class="dim">비슷한 줄이 없어요</p></div>`}</div>`).join("")}
    ${r.extra.length ? `<div class="group-label">악보에만 있는 가사 <span class="dim">— 부르지 않는 절이면 괜찮아요</span></div><div class="group">${r.extra.map((x) => `<div class="row"><span class="wrap">${esc(x)}</span></div>`).join("")}</div>` : ""}
    <div class="btn-row"><button class="btn" id="cmpBack">다른 악보로</button><button class="btn primary" id="cmpDone">확인 끝</button></div>`;
  if (cmp.busy) return;
  if (!r) {
    const d = $("#cmpDrop"), send = (files) => runCompare([...files]);
    d.onclick = () => { const f = document.createElement("input"); f.type = "file"; f.multiple = true; f.accept = ".jpg,.jpeg,.png,.webp,.pdf"; f.onchange = () => send(f.files); f.click(); };
    d.ondragover = (e) => { e.preventDefault(); d.classList.add("over"); }; d.ondragleave = () => d.classList.remove("over");
    d.ondrop = (e) => { e.preventDefault(); e.stopPropagation(); send(e.dataTransfer.files); };
    $("#cmpText").oninput = (e) => (cmp.score = e.target.value);
    $("#cmpGo").onclick = () => (cmp.score.trim() ? runCompare([]) : toast("악보를 넣거나 가사를 붙여넣어 주세요"));
    return;
  }
  $$("[data-fix]", b).forEach((x) => (x.onclick = () => {
    const f = r.lines[+x.dataset.fix], rows = it.text.split("\n"); rows[f.line] = f.fixed; it.text = rows.join("\n");
    r.lines.splice(+x.dataset.fix, 1); r.same++; persist(); renderEditor(); schedulePreview(); renderCompare();
  }));
  $("#cmpBack").onclick = () => { cmp.res = null; renderCompare(); };
  $("#cmpDone").onclick = () => { it.checked_score = true; persist(); renderEditor(); closeSheets(); toast("악보와 맞춰 봤다고 표시했어요"); };
}
async function runCompare(files) {
  const it = svc.items.find((x) => x.id === cmp.id); if (!it) return;
  const fd = new FormData(); fd.append("text", it.text); fd.append("title", it.title || ""); fd.append("score", files.length ? "" : cmp.score); files.forEach((f) => fd.append("files", f, f.name));
  cmp.busy = !!files.length; renderCompare();
  let r; try { const x = await fetch("/api/compare", { method: "POST", body: fd }); r = { ok: x.ok, data: await x.json().catch(() => null) }; } catch (e) { r = { ok: false }; }
  cmp.busy = false;
  if (!r.ok) { renderCompare(); if (r.data?.need_login) { closeSheets(); openWizard(1); } toast(r.data?.error || "맞춰 보지 못했어요"); return; }
  cmp.score = r.data.score; cmp.res = r.data; renderCompare();
}

/* ---------- 보내기 전 점검 ---------- */
async function runPreflight(box) {
  box.innerHTML = `<div class="note">점검하는 중이에요…</div>`;
  const r = await api("/api/preflight", { method: "POST", body: { service: svc } }); if (!box.isConnected) return;
  expNames = r.data?.names || []; if ($("#expNames ul")) { $("#expNames ul").innerHTML = expNames.map((n) => `<li>${esc(n)}</li>`).join(""); $("#expNames summary").textContent = `만들어질 이름 ${expNames.length}개 보기`; }
  const all = r.data?.issues || [], bad = all.filter((x) => x.level === "bad").length;
  if (!r.ok) { box.innerHTML = `<div class="note">점검하지 못했어요. 저장은 할 수 있어요.</div>`; return; }
  box.innerHTML = !all.length ? `<div class="note good">점검에서 걸린 것이 없어요.</div>`
    : `<details class="pre" ${bad ? "open" : ""}><summary><b>${bad ? `고칠 것 ${bad}개` : "꼭 고칠 것은 없어요"}</b>${all.length - bad ? ` · 확인할 것 ${all.length - bad}개` : ""}</summary>
      ${all.map((x, i) => `<div class="pre-row ${x.level}"><i>${x.level === "bad" ? "고칠 것" : "확인"}</i><span>${x.title ? `<b>${esc(x.title)}</b> ` : ""}${esc(x.text)}</span>${x.id ? `<button class="btn tool" data-pre="${i}">보기</button>` : ""}</div>`).join("")}</details>`;
  $$("[data-pre]", box).forEach((b) => (b.onclick = async () => { const x = all[+b.dataset.pre]; closeSheets(); await select(x.id); if (x.slide) { slideIdx = x.slide; renderPreview(); } }));
}
/* 보낸 뒤: 방송 PC에 들어갔는지(라이브러리 이름만 읽음) */
function pcCheckBox(names) {
  return `<div class="group-label">방송 PC에 도착했는지</div><div class="group"><div class="row"><span>방송 PC 주소</span><span class="look-addr"><input id="pcAddr" value="${esc(S.pc_api)}" placeholder="192.168.0.20:1025" spellcheck="false"><button class="btn tool" id="pcGo">확인하기</button></span></div><div id="pcOut"></div></div>
    <small class="hint">PC에서 동기화하거나 파일을 가져온 뒤 눌러 주세요. 이름만 읽고 PC는 건드리지 않아요.</small>`;
}
function wirePcCheck(names) {
  const b = $("#pcGo"); if (!b) return;
  b.onclick = async () => {
    const addr = $("#pcAddr").value.trim(); b.disabled = true; b.textContent = "보는 중…";
    if (addr !== S.pc_api) { S.pc_api = addr; await api("/api/settings", { method: "PUT", body: { pc_api: addr } }); }
    const r = await api("/api/pc_check", { method: "POST", body: { addr, names } }); b.disabled = false; b.textContent = "확인하기";
    $("#pcOut").innerHTML = `<div class="row"><span class="wrap">${!r.ok ? esc(r.data?.error || "확인하지 못했어요") : r.data.missing.length ? `<b>${r.data.missing.length}개가 아직 없어요</b><br>${r.data.missing.map(esc).join("<br>")}` : `${r.data.found.length}개 모두 들어갔어요 (라이브러리 「${r.data.library.map(esc).join("」 「")}」)`}</span></div>`;
  };
}
