/* 검토 화면(파워포인트처럼 왼쪽 목록 · 오른쪽 큰 슬라이드)과 간편 모드.
   장마다 고친 것은 항목의 tweaks에 「자동으로 나온 글#몇 번째」를 열쇠로 저장 → 서버 layout._apply_tweaks가 입힌다.
   화면 가득으로 만드는 예배는 tweaks_full에 따로 저장한다. */
const TW = () => (isFull() ? "tweaks_full" : "tweaks");

/* ---------- 검토 ---------- */
let rv = { data: {}, id: null, i: 0, bg: "camera", typing: null };
const rvItems = () => svc.items.filter((x) => x.enabled !== false);
const rvSlides = (id) => rv.data[id] || [];
const rvCur = () => rvSlides(rv.id)[rv.i];
const rvItem = () => svc.items.find((x) => x.id === rv.id);
const mainOf = (s) => s.texts.find((t) => t.role === "가사" || t.role === "main");

async function rvLoad(it) {
  const r = await api("/api/slides", { method: "POST", body: { item: it, review: true, ...screenOf() } });
  rv.data[it.id] = r.data || [];
  delete slidesCache[it.id];  // 편집 화면 미리보기도 새로
}
async function openReview(startId) {
  const items = rvItems();
  if (!items.length) { toast("먼저 예배 순서를 넣어 주세요"); return; }
  $("#review").hidden = false; document.body.classList.add("reviewing");
  $("#rvList").innerHTML = `<div class="working"><div class="spinner"></div><b>슬라이드를 모으는 중이에요</b></div>`;
  rv.data = {};
  await Promise.all(items.map(rvLoad));
  rv.id = startId && rv.data[startId] ? startId : (selId && rv.data[selId] ? selId : items[0].id);
  rv.i = Math.min(rv.id === selId ? slideIdx : 0, Math.max(0, rvSlides(rv.id).length - 1));
  rvRender();
}
function closeReview() {
  $("#review").hidden = true; document.body.classList.remove("reviewing");
  if (rv.id) { selId = rv.id; slideIdx = rv.i; }
  Promise.all(svc.items.map(loadSlides)).then(() => { renderAll(); });
}
function rvFlat() {
  const out = [];
  for (const it of rvItems()) rvSlides(it.id).forEach((_, i) => out.push([it.id, i]));
  return out;
}
function rvGo(id, i) {
  rv.id = id; rv.i = i; rvRender();
  $(`.rv-thumb[data-id="${id}"][data-i="${i}"]`)?.scrollIntoView({ block: "nearest" });
}
function rvStep(d) {
  const f = rvFlat(), k = f.findIndex(([id, i]) => id === rv.id && i === rv.i);
  const n = f[Math.max(0, Math.min(f.length - 1, k + d))];
  if (n) rvGo(n[0], n[1]);
}

function rvRender() { rvRenderList(); rvRenderStage(); rvRenderPanel(); }
function rvRenderList() {
  const items = rvItems();
  let total = 0, warns = 0, hidden = 0, edited = 0;
  $("#rvList").innerHTML = items.map((it, n) => {
    const sl = rvSlides(it.id);
    const w = sl.filter((s) => s.warns?.length).length + (sl.length ? 0 : 1);
    total += sl.filter((s) => !s.hidden).length; warns += w; hidden += sl.filter((s) => s.hidden).length; edited += sl.filter((s) => s.edited).length;
    return `<div class="rv-group ${it.id === rv.id ? "cur" : ""}" data-id="${it.id}">
      <div class="rv-gh" draggable="true" data-id="${it.id}" title="끌어서 순서 바꾸기">
        <span class="num">${n + 1}</span><i class="kind ${it.kind}"></i><span class="t">${esc(itemTitle(it))}</span>
        ${w ? `<span class="rv-w" title="확인할 장">⚠ ${w}</span>` : ""}<span class="c">${sl.filter((s) => !s.hidden).length}장</span></div>
      <div class="rv-thumbs">${!sl.length ? `<button class="rv-empty" data-fill="${it.id}">${it.kind === "bible" ? "본문" : "내용"}이 비어 있어요 — 눌러서 넣기</button>` : ""}${sl.map((s, i) => `<div class="rv-thumb ${it.id === rv.id && i === rv.i ? "sel" : ""} ${s.hidden ? "hid" : ""}" data-id="${it.id}" data-i="${i}">
          <div class="frame bg-${rv.bg}">${slideHTML(s)}</div>
          <span class="rv-badges">${s.warns?.length ? `<b class="w" title="${esc(s.warns.join(" · "))}">⚠</b>` : ""}${s.edited ? `<b class="e" title="손본 장">✎</b>` : ""}${s.hidden ? `<b class="h">뺀 장</b>` : ""}</span>
          <span class="rv-no">${i + 1}</span></div>`).join("")}</div></div>`;
  }).join("");
  $("#rvSum").textContent = `${items.length}개 항목 · ${total}장${edited ? ` · 손본 장 ${edited}` : ""}${hidden ? ` · 뺀 장 ${hidden}` : ""}${warns ? ` · ⚠ ${warns}` : ""}`;
  $("#rvWarnNext").disabled = !warns;
  $$(".rv-thumb").forEach((t) => (t.onclick = () => rvGo(t.dataset.id, +t.dataset.i)));
  $$(".rv-empty").forEach((b) => (b.onclick = () => { rv.id = b.dataset.id; rv.i = 0; closeReview(); }));
  $$(".rv-gh").forEach((h) => {
    h.onclick = () => rvGo(h.dataset.id, 0);
    h.ondragstart = (e) => { e.dataTransfer.setData("text/rv", h.dataset.id); };
    h.ondragover = (e) => { if (e.dataTransfer.types.includes("text/rv")) { e.preventDefault(); h.classList.add("drag-over"); } };
    h.ondragleave = () => h.classList.remove("drag-over");
    h.ondrop = (e) => {
      e.preventDefault(); h.classList.remove("drag-over");
      const from = svc.items.findIndex((x) => x.id === e.dataTransfer.getData("text/rv"));
      if (from < 0) return;
      const [m] = svc.items.splice(from, 1);
      svc.items.splice(svc.items.findIndex((x) => x.id === h.dataset.id), 0, m);
      persist(); rvRenderList();
    };
  });
}
function rvRenderStage() {
  const s = rvCur(), st = $("#rvStage");
  st.className = `stage bg-${rv.bg}`;
  st.innerHTML = s ? slideHTML(s, true) : "";
  st.classList.toggle("hid", !!s?.hidden);
  const n = rvSlides(rv.id).length;
  $("#rvPos").textContent = s ? `${rv.i + 1} / ${n}장${s.hidden ? " · 뺀 장(내보내지 않음)" : ""}` : "";
  $(".tx", st)?.addEventListener("click", () => $("#rvText")?.focus());
}

const LAYOUTS = { lyrics: [["center", "아래 2줄"], ["left", "왼쪽"], ["right", "오른쪽"], ["middle", "가운데 2줄"]], bible: [["center", "가운데 아래"], ["left", "왼쪽 아래"]] };
function rvRenderPanel() {
  const s = rvCur(), it = rvItem(), p = $("#rvPanel");
  if (!s || !it) { p.innerHTML = ""; return; }
  const m = mainOf(s), t = (it[TW()] || {})[s.key] || {};
  const lay = LAYOUTS[it.kind];
  const curLayout = t.layout || it.layout || "center";
  const nxt = rvSlides(rv.id)[rv.i + 1];
  p.innerHTML = `
    <div class="rv-head"><i class="kind ${it.kind}"></i><b>${esc(itemTitle(it))}</b><span>${esc(s.name)}</span>
      ${s.edited ? `<span class="pill">손본 장</span>` : ""}${s.hidden ? `<span class="pill gray">뺀 장</span>` : ""}</div>
    ${s.warns?.length ? `<div class="rv-warn">${s.warns.map((w) => `<div>⚠ ${esc(w)}</div>`).join("")}</div>` : ""}
    ${m ? `<label class="rv-text"><textarea id="rvText" rows="3" spellcheck="false">${esc(m.text)}</textarea>
      <small class="hint">줄 바꾸고 싶은 자리에서 Enter. 고친 것은 이 장에만 들어가요.</small></label>` : ""}
    <div class="rv-tools">
      ${m && ["lyrics", "bible", "title", "label", "sermon"].includes(it.kind) ? `<div class="rv-tg"><span>줄</span><button class="btn tool" data-act="up" title="둘째 줄 첫 낱말을 첫째 줄로">◀ 낱말 올리기</button><button class="btn tool" data-act="down" title="첫째 줄 끝 낱말을 둘째 줄로">낱말 내리기 ▶</button></div>` : ""}
      ${m && it.kind !== "cover" ? `<div class="rv-tg"><span>장</span><button class="btn tool" data-act="split" title="글 칸의 커서 자리에서 두 장으로">커서 자리에서 나누기</button><button class="btn tool" data-act="merge" ${nxt ? "" : "disabled"}>다음 장과 합치기</button>
        <button class="btn tool ${s.hidden ? "on" : ""}" data-act="hide">${s.hidden ? "다시 넣기" : "이 장 빼기"}</button></div>` : ""}
      ${m ? `<div class="rv-tg"><span>글자</span><button class="btn tool" data-act="smaller">−</button><b class="rv-size">${m.size}pt</b><button class="btn tool" data-act="bigger">＋</button></div>` : ""}
      ${lay && !isFull() ? `<div class="rv-tg"><span>자리</span><div class="seg small" id="rvLayout">${lay.map(([v, l]) => `<button data-v="${v}" class="${curLayout === v ? "on" : ""}">${l}</button>`).join("")}</div></div>` : ""}
      <div class="rv-tg end">${s.edited ? `<button class="btn ghost" data-act="reset">이 장 되돌리기</button>` : ""}
        ${Object.keys(it[TW()] || {}).length ? `<button class="btn ghost" data-act="resetAll">이 항목 모두 되돌리기</button>` : ""}
        <button class="btn ghost" data-act="edit">항목 편집으로</button></div>
    </div>`;
  const ta = $("#rvText");
  if (ta) ta.oninput = () => { clearTimeout(rv.typing); rv.typing = setTimeout(() => rvSetText(ta.value), 350); };
  $$("[data-act]", p).forEach((b) => (b.onclick = () => rvAct(b.dataset.act)));
  $$("#rvLayout button").forEach((b) => (b.onclick = () => rvTweak((tw) => { tw.layout = b.dataset.v === (it.layout || "center") ? undefined : b.dataset.v; })));
}

/* 장 고치기 */
function rvParts(it, s) {
  const t = (it[TW()] || {})[s.key] || {};
  return (typeof t.text === "string" ? t.text : s.orig).split("\n\n");
}
async function rvCommit(it, keep) {
  for (const [k, v] of Object.entries(it[TW()] || {})) {  // 빈 것 정리
    Object.keys(v).forEach((x) => v[x] === undefined && delete v[x]);
    if (!Object.keys(v).length) delete it[TW()][k];
  }
  if (it[TW()] && !Object.keys(it[TW()]).length) delete it[TW()];
  persist();
  await rvLoad(it);
  const n = rvSlides(it.id).length;
  rv.i = Math.max(0, Math.min(n - 1, keep ?? rv.i));
  rvRenderList(); rvRenderStage();
}
async function rvTweak(fn, key) {
  const it = rvItem(), s = rvCur(); if (!it || !s) return;
  it[TW()] = it[TW()] || {};
  const k = key || s.key;
  const tw = (it[TW()][k] = it[TW()][k] || {});
  fn(tw, it, s);
  await rvCommit(it);
  rvRenderPanel();
}
function rvSetTextParts(tw, s, parts) {
  const full = parts.join("\n\n");
  tw.text = full === s.orig ? undefined : full;
}
async function rvSetText(val) {
  const it = rvItem(), s = rvCur(); if (!it || !s) return;
  const parts = rvParts(it, s);
  parts[s.part || 0] = val.replace(/\n{2,}/g, "\n").replace(/^\n+|\n+$/g, "");
  it[TW()] = it[TW()] || {};
  const tw = (it[TW()][s.key] = it[TW()][s.key] || {});
  rvSetTextParts(tw, s, parts);
  await rvCommit(it);
  // 글 칸은 그대로 두고 머리·경고만 새로(쓰는 중 커서가 튀지 않게)
  const cur = rvCur(); const head = $(".rv-warn");
  if (cur?.warns?.length) {
    const html = cur.warns.map((w) => `<div>⚠ ${esc(w)}</div>`).join("");
    if (head) head.innerHTML = html; else $(".rv-head").insertAdjacentHTML("afterend", `<div class="rv-warn">${html}</div>`);
  } else head?.remove();
}
async function rvAct(act) {
  const it = rvItem(), s = rvCur(); if (!it || !s) return;
  const m = mainOf(s);
  if (act === "edit") { closeReview(); return; }
  if (act === "reset") return rvTweak((tw, it2) => { Object.keys(tw).forEach((k) => delete tw[k]); });
  if (act === "resetAll") { delete it[TW()]; await rvCommit(it, 0); rvRenderPanel(); return; }
  if (act === "hide") return rvTweak((tw) => { tw.hide = s.hidden ? undefined : true; });
  if (act === "bigger" || act === "smaller") return rvTweak((tw) => { tw.size = Math.max(20, Math.min(200, (m.size || 72) + (act === "bigger" ? 4 : -4))); });
  if (act === "up" || act === "down") {
    const lines = m.text.split("\n");
    if (lines.length < 2) { toast("두 줄인 장에서 쓸 수 있어요"); return; }
    if (act === "down") { const w = lines[0].split(" "); if (w.length < 2) return; lines[1] = w.pop() + " " + lines[1]; lines[0] = w.join(" "); }
    else { const w = lines[1].split(" "); if (w.length < 2) return; lines[0] = lines[0] + " " + w.shift(); lines[1] = w.join(" "); }
    return rvTweak((tw) => { const parts = rvParts(it, s); parts[s.part || 0] = lines.join("\n"); rvSetTextParts(tw, s, parts); });
  }
  if (act === "split") {
    const ta = $("#rvText"), pos = ta ? ta.selectionStart : 0, txt = ta ? ta.value : m.text;
    let a = txt.slice(0, pos).trim(), b = txt.slice(pos).trim();
    if (!a || !b) {  // 커서가 끝에 있으면 줄 사이에서
      const lines = txt.split("\n");
      if (lines.length < 2) { toast("글 칸에서 나눌 자리에 커서를 두고 눌러 주세요"); return; }
      const h = Math.ceil(lines.length / 2); a = lines.slice(0, h).join("\n"); b = lines.slice(h).join("\n");
    }
    return rvTweak((tw) => { const parts = rvParts(it, s); parts.splice(s.part || 0, 1, a, b); rvSetTextParts(tw, s, parts); });
  }
  if (act === "merge") {
    const nx = rvSlides(it.id)[rv.i + 1]; if (!nx) return;
    it[TW()] = it[TW()] || {};
    const tw = (it[TW()][s.key] = it[TW()][s.key] || {});
    const parts = rvParts(it, s);
    if (nx.key === s.key) {  // 같은 장을 나눈 조각끼리
      parts.splice(s.part, 2, parts[s.part] + "\n" + parts[s.part + 1]);
      rvSetTextParts(tw, s, parts);
    } else {
      parts[s.part || 0] = parts[s.part || 0] + "\n" + mainOf(nx).text;
      rvSetTextParts(tw, s, parts);
      const nparts = rvParts(it, nx), ntw = (it[TW()][nx.key] = it[TW()][nx.key] || {});
      if (nparts.length > 1) { nparts.shift(); rvSetTextParts(ntw, nx, nparts); } else ntw.hide = true;
    }
    await rvCommit(it); rvRenderPanel(); toast("다음 장과 합쳤어요"); return;
  }
}

function bindReview() {
  $("#btnReview").onclick = () => openReview();
  $("#rvClose").onclick = closeReview;
  $("#rvExport").onclick = () => { closeReview(); exportFlow(); };
  $("#rvWarnNext").onclick = () => {
    const f = rvFlat(), k = f.findIndex(([id, i]) => id === rv.id && i === rv.i);
    const order = [...f.slice(k + 1), ...f.slice(0, k + 1)];
    const hit = order.find(([id, i]) => rvSlides(id)[i]?.warns?.length);
    if (hit) rvGo(hit[0], hit[1]);
  };
  $$("#rvBg button").forEach((b) => (b.onclick = () => { rv.bg = b.dataset.bg; $$("#rvBg button").forEach((x) => x.classList.toggle("on", x === b)); rvRenderList(); rvRenderStage(); }));
  document.addEventListener("keydown", (e) => {
    if ($("#review").hidden) return;
    const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
    if (e.key === "Escape") { if (typing) document.activeElement.blur(); else closeReview(); return; }
    if (typing) return;
    if (["ArrowDown", "ArrowRight", "PageDown"].includes(e.key)) { e.preventDefault(); rvStep(1); }
    if (["ArrowUp", "ArrowLeft", "PageUp"].includes(e.key)) { e.preventDefault(); rvStep(-1); }
  });
}

/* ---------- 간편 모드: 주보 → 예배 양식 → 만들기 → 검토 ---------- */
let easy = { files: [], note: "", preset: "", busy: false };
const EASY_DEFAULT = { lyrics_layout: "center", title_first: false, verse_numbers: true, amen: true, bible_layout: "center",
  covers: true, cover_style: "deep", library: true };
const easyOpt = () => ({ ...EASY_DEFAULT, ...(S.easy_opts || {}), ...((S.presets || []).find((p) => p.name === easy.preset)?.opts || {}) });

function openEasy() {
  closeSheets(); openSheet("#easySheet"); renderEasy();
  if (!aiState) refreshAI().then(renderEasy);
}
function renderEasy() {
  const o = easyOpt(), presets = S.presets || [], b = $("#easyBody");
  const ok = aiState?.logged_in;
  b.innerHTML = easy.busy ? b.innerHTML : `
    <p class="pane-lead">주보를 넣고 예배 양식을 고르면 순서·가사·디자인을 한 번에 만들고, 바로 한 장씩 검토하는 화면으로 넘어가요.</p>
    <div class="group-label">① 주보 <span style="color:var(--text-3)">— 사진·PDF·hwpx, 악보·원고도 함께</span></div>
    <div class="drop" id="easyDrop"><b>주보를 끌어다 놓거나 눌러서 고르세요</b><small>그림, PDF, hwpx, docx, txt</small></div>
    <div class="chips">${easy.files.map((f, i) => `<span class="chip"><span>${esc(f.name)}</span><button data-erm="${i}">×</button></span>`).join("")}</div>
    <textarea id="easyNote" class="memo" rows="2" placeholder="메모 (선택): 예배 이름, 빠진 순서, 곡 진행 등">${esc(easy.note)}</textarea>
    <div class="group-label">② 예배 양식</div>
    <div class="easy-preset">
      <select id="easyPreset"><option value="">지금 디자인 그대로</option>${presets.map((p) => `<option ${p.name === easy.preset ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
      <button class="btn ghost" id="easySave">지금 설정을 양식으로 저장…</button>${easy.preset ? `<button class="btn ghost danger" id="easyDel">양식 지우기</button>` : ""}
    </div>
    <div class="group easy-opts">
      <div class="row"><span>찬양 가사 자리</span>${seg("lyrics_layout", o.lyrics_layout, LAYOUTS.lyrics)}</div>
      <div class="row"><span>성경 자리</span>${seg("bible_layout", o.bible_layout, LAYOUTS.bible)}</div>
      <div class="row"><span>찬송가·CCM은 라이브러리 가사 쓰기</span><span class="switch"><input type="checkbox" data-eo="library" ${o.library ? "checked" : ""}></span></div>
      <div class="row"><span>찬송가 절 번호 · 끝에 아멘</span><span class="switch"><input type="checkbox" data-eo="verse_numbers" ${o.verse_numbers ? "checked" : ""}></span></div>
      <div class="row"><span>첫 장에 곡 제목</span><span class="switch"><input type="checkbox" data-eo="title_first" ${o.title_first ? "checked" : ""}></span></div>
      <div class="row"><span>대기·마침 화면 넣기</span><span class="switch"><input type="checkbox" data-eo="covers" ${o.covers ? "checked" : ""}></span></div>
      ${o.covers ? `<div class="row"><span>대기·마침 배경</span>${seg("cover_style", o.cover_style, Object.entries(COVER_STYLES))}</div>` : ""}
      <div class="row"><span>디자인</span><span class="easy-design">${esc(styleName(S.bar_style))} · <i style="background:${S.accent}"></i>${S.bar_motion ? " · 바 모션" : ""}${lookName((S.looks || {}).lyrics) ? ` · 찬양 룩 「${esc(lookName(S.looks.lyrics))}」` : ""}</span></div>
    </div>
    `;
  $("#easyFoot").innerHTML = easy.busy ? "" : ok ? `<button class="btn primary big" id="easyGo">만들고 검토하기</button>`
    : `<span>AI 로그인이 필요해요.</span><button class="btn primary big" id="easyLogin">로그인하러 가기</button>`;
  if (easy.busy) return;
  const d = $("#easyDrop"), pick = () => { const f = document.createElement("input"); f.type = "file"; f.multiple = true; f.accept = ".jpg,.jpeg,.png,.webp,.pdf,.hwpx,.docx,.txt,.md";
    f.onchange = () => { easy.files.push(...f.files); renderEasy(); }; f.click(); };
  d.onclick = pick;
  d.ondragover = (e) => { e.preventDefault(); d.classList.add("over"); };
  d.ondragleave = () => d.classList.remove("over");
  d.ondrop = (e) => { e.preventDefault(); e.stopPropagation(); easy.files.push(...e.dataTransfer.files); renderEasy(); };
  $$("[data-erm]").forEach((x) => (x.onclick = () => { easy.files.splice(+x.dataset.erm, 1); renderEasy(); }));
  $("#easyNote").oninput = (e) => (easy.note = e.target.value);
  const setOpt = async (k, v) => {
    if (easy.preset) { const p = S.presets.find((x) => x.name === easy.preset); p.opts = { ...(p.opts || {}), [k]: v }; await saveSettingsQuiet({ presets: S.presets }); }
    else await saveSettingsQuiet({ easy_opts: { ...(S.easy_opts || {}), [k]: v } });
    renderEasy();
  };
  $$("[data-eo]").forEach((x) => (x.onchange = () => setOpt(x.dataset.eo, x.checked)));
  $$("#easyBody .seg[data-opt]").forEach((g) => $$("button", g).forEach((x) => (x.onclick = () => setOpt(g.dataset.opt, x.dataset.v))));
  $("#easyPreset").onchange = async (e) => {
    easy.preset = e.target.value;
    const p = (S.presets || []).find((x) => x.name === easy.preset);
    if (p?.design) { await saveSettings(p.design); toast(`「${p.name}」 디자인으로 바꿨어요`); }
    renderEasy();
  };
  $("#easySave").onclick = async () => {
    const name = (prompt("양식 이름 (예: 주일 1부, 금요기도회)", easy.preset || svc.title || "") || "").trim(); if (!name) return;
    const design = { accent: S.accent, bar_style: S.bar_style, church_bars: S.church_bars || {}, church_theme: S.church_theme || {}, font: S.font, bar_motion: !!S.bar_motion, looks: S.looks };
    const list = (S.presets || []).filter((x) => x.name !== name);
    list.push({ name, design, opts: easyOpt() });
    await saveSettingsQuiet({ presets: list }); easy.preset = name; renderEasy(); toast(`양식 「${name}」을 저장했어요`);
  };
  if ($("#easyDel")) $("#easyDel").onclick = async () => {
    if (!confirm(`양식 「${easy.preset}」을 지울까요? (만든 자막은 그대로예요)`)) return;
    await saveSettingsQuiet({ presets: (S.presets || []).filter((x) => x.name !== easy.preset) }); easy.preset = ""; renderEasy();
  };
  if ($("#easyLogin")) $("#easyLogin").onclick = () => { closeSheets(); openWizard(1); };
  if ($("#easyGo")) $("#easyGo").onclick = runEasy;
}
async function saveSettingsQuiet(patch) {
  const r = await api("/api/settings", { method: "PUT", body: patch }); S = r.data.settings;
}
async function runEasy() {
  if (!easy.files.length && !easy.note.trim()) { toast("주보를 넣거나 메모를 적어 주세요"); return; }
  const o = easyOpt(), b = $("#easyBody"), t0 = Date.now();
  easy.busy = true; $("#easyFoot").innerHTML = "";
  const step = (msg) => { b.innerHTML = `<div class="working"><div class="spinner"></div><b>${msg}</b><small id="easyTime"></small></div>`; };
  step(`${esc(PROVIDERS[prov()]?.name || "AI")}가 주보를 읽고 순서를 만드는 중이에요`);
  const tick = setInterval(() => { const el = $("#easyTime"); if (el) el.textContent = `${Math.round((Date.now() - t0) / 1000)}초 · 보통 1~3분. 창을 닫지 말아 주세요.`; }, 1000);
  const fd = new FormData();
  easy.files.forEach((f) => fd.append("files", f, f.name));
  fd.append("note", easy.note); fd.append("link", ""); fd.append("provider", prov());
  let r;
  try { const res = await fetch("/api/ai/build", { method: "POST", body: fd }); r = { ok: res.ok, data: await res.json().catch(() => null) }; }
  catch (e) { r = { ok: false, data: { error: "서버에 연결하지 못했어요." } }; }
  if (!r.ok) { clearInterval(tick); easy.busy = false; renderEasy(); toast(r.data?.error || "만들지 못했어요"); return; }
  const d = r.data, items = d.items || [];
  let fromLib = 0;
  for (const x of items) {
    x.id = uid(); x.enabled = true;
    if (x.kind === "lyrics") {
      x.layout = o.lyrics_layout; if (o.title_first) x.title_first = true;
      const hymn = /찬송|^\s*\d{1,3}\s*장|\d{1,3}\s*장/.test(x.title || "");
      if (hymn && o.verse_numbers) { x.verse_numbers = true; x.amen = true; }
      if (o.library && x.title) {
        const num = (x.title.match(/(\d{1,3})\s*장/) || [])[1];
        const q = num || x.title;
        if ($(".working b")) $(".working b").textContent = `라이브러리에서 「${x.title}」을 찾는 중이에요`;
        const hits = (await api(`/api/library/find?q=${encodeURIComponent(q)}`)).data || [];
        const hit = num ? hits[0] : hits.find((h) => normT(h.name) === normT(x.title)) || (hits.length === 1 ? hits[0] : null);
        if (hit && (!(x.text || "").trim() || hymn)) {
          const ly = (await api("/api/library/lyrics", { method: "POST", body: { path: hit.path } })).data;
          if (ly?.text) { x.text = ly.text; if (num) x.title = ly.title; delete x.ai; fromLib++; }
        }
      }
    }
    if (x.kind === "bible") x.layout = o.bible_layout;
  }
  const title = d.title || "새 예배";
  if (o.covers) {
    items.unshift({ id: uid(), kind: "cover", mode: "intro", text: title, cover_style: o.cover_style, enabled: true });
    items.push({ id: uid(), kind: "cover", mode: "outro", text: "", cover_style: o.cover_style, enabled: true });
  }
  clearInterval(tick);
  const made = await finishBuild({ title, date: d.date || nextSunday(), items });
  await useService(made);
  easy = { files: [], note: "", preset: easy.preset, busy: false };
  closeSheets();
  const need = items.filter(needsText).length;
  toast(`${items.length}개 항목을 만들었어요${fromLib ? ` · 라이브러리 가사 ${fromLib}곡` : ""}${need ? ` · 채울 곳 ${need}` : ""}`);
  await openReview(items[0]?.id);
}

bindReview();

