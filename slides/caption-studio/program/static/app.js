const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const KINDS = {
  lyrics: { name: "찬양 가사", sub: "빈 줄로 단락을 나누고, [V1]·[C] 같은 이름을 첫 줄에 쓸 수 있어요" },
  bible: { name: "성경 말씀", sub: "절 번호를 앞에 두면 절마다 장을 넘기고 장절 꼬리표를 붙여요" },
  title: { name: "설교 제목", sub: "제목과 본문(또는 설교자)을 한 장에" },
  label: { name: "순서 자막", sub: "대표기도 · 성경봉독 · 특송처럼 순서와 이름을 한 줄로" },
  cover: { name: "대기·마침 화면", sub: "교회 이름 · 예배 이름 · 교회 마크를 넣은 첫 화면과 마지막 화면" },
  page: { name: "전체화면 글", sub: "교회소식 · 신앙고백처럼 화면 가득 읽는 글(밝은 판)" },
  sermon: { name: "설교 자막", sub: "원고를 붙여넣으면 본문 구절 · 대지 · 질문 · 강조 글을 장마다 나눠요" },
  prayer: { name: "기도 명단", sub: "한 줄에 한 사람 — 이름은 크게, 기도 제목은 다른 색으로 나눠요" },
  video: { name: "영상", sub: "인트로 · 광고 · 간증 영상을 화면 가득 틀어요" },
  picture: { name: "그림 장", sub: "설교 사진·인용문 그림을 화면 가득 — 세로 사진은 양옆을 흐리게 채워요" },
};
const COVER_STYLES = { deep: "깊은 빛", light: "밝은 빛", black: "검정" };
const SWATCHES = ["#5e5ce6", "#0a84ff", "#30b0c7", "#30a46c", "#8a9a5b", "#c28a3a", "#f08c00", "#e5484d", "#bf5af2", "#3a3a3c"];
let S = {}, FONTS = [], BARSTYLES = {}, BGS = [], SOUNDS = [], CHURCH = { sets: {}, slots: {}, bars: {}, defaults: {} };
let svc = null, selId = null, slideIdx = 0, slidesCache = {}, saveTimer = null, previewTimer = null, bg = "camera";

const api = async (url, opt = {}) => {
  const r = await fetch(url, { headers: { "Content-Type": "application/json" }, ...opt, body: opt.body ? JSON.stringify(opt.body) : undefined });
  return { ok: r.ok, status: r.status, data: await r.json().catch(() => null) };
};
const uid = () => Math.random().toString(36).slice(2, 10);
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
function toast(msg, act) {  // act: { label, go } — 누를 수 있는 알림은 더 오래 보여 줌
  const t = $("#toast"); t.textContent = msg || "";
  if (act) { const b = document.createElement("button"); b.textContent = act.label; b.onclick = () => { t.hidden = true; act.go(); }; t.append(b); }
  t.hidden = false; clearTimeout(t._h); t._h = setTimeout(() => (t.hidden = true), act ? 7000 : 2600);
}
const toastUndo = (msg) => toast(msg, { label: "되돌리기", go: undo });
function nextSunday() { const d = new Date(); d.setDate(d.getDate() + ((7 - d.getDay()) % 7)); return d.toISOString().slice(0, 10); }
function svcKey() { return `${(svc.date || "").replaceAll("-", "").slice(2)} ${svc.title || "예배"}`.trim(); }

const blankService = () => ({ title: "새 예배", date: nextSunday(), items: [] });

/* ---------- 저장 · 되돌리기 ----------
   고칠 때마다 persist()가 앞 모습을 past에 쌓는다. 같은 칸에 이어 쓰는 글자는 한 번으로 묶는다. */
let hist = { past: [], future: [], last: "", at: 0, field: "" }, savedKey = null, saving = Promise.resolve();
function resetHistory() { hist = { past: [], future: [], last: JSON.stringify(svc), at: 0, field: "" }; renderUndo(); }
function track() {
  const now = JSON.stringify(svc); if (now === hist.last) return;
  const el = document.activeElement, typing = el && (el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && !["checkbox", "file"].includes(el.type)));
  const field = typing ? `${selId}|${el.dataset.f || el.dataset.fill || el.id}` : "";
  if (!(field && field === hist.field && Date.now() - hist.at < 1500)) { hist.past.push(hist.last); if (hist.past.length > 100) hist.past.shift(); }
  Object.assign(hist, { last: now, at: Date.now(), field, future: [] }); renderUndo();
}
function renderUndo() {
  $("#btnUndo").disabled = $("#rvUndo").disabled = !hist.past.length; $("#btnRedo").disabled = !hist.future.length;
}
async function travel(from, to) {
  if (!from.length) return;
  to.push(hist.last); hist.last = from.pop(); hist.field = "";
  const was = new Map(svc.items.map((x) => [x.id, JSON.stringify(x)]));
  svc = JSON.parse(hist.last);
  const changed = svc.items.filter((x) => was.get(x.id) !== JSON.stringify(x));
  changed.forEach((x) => delete slidesCache[x.id]);
  if (selId && changed.length && !changed.some((x) => x.id === selId)) selId = changed[0].id;   // 달라진 항목을 보여 줌
  if (selId && !cur()) selId = null;
  $("#svcTitle").value = svc.title || ""; $("#svcDate").value = svc.date || "";
  queueSave(); renderUndo();
  if (!$("#review").hidden) { await Promise.all(changed.map(rvLoad)); if (!rvItem()) rv.id = svc.items[0]?.id; rv.i = Math.min(rv.i, Math.max(0, rvSlides(rv.id).length - 1)); rvRender(); return; }
  if (changed.length) await Promise.all(changed.map(loadSlides));
  renderAll();
}
const undo = () => travel(hist.past, hist.future), redo = () => travel(hist.future, hist.past);
function persist() { track(); queueSave(); }
function queueSave() { clearTimeout(saveTimer); saveTimer = setTimeout(() => (saving = saving.then(save, save)), 500); }
async function save() {
  if (!svc.items.length && !savedKey) return;   // 빈 새 예배는 저장본을 만들지 않음
  const key = svcKey(), q = !savedKey ? "?fresh=1" : savedKey !== key ? `?from=${encodeURIComponent(savedKey)}` : "";
  let r; try { r = await api(`/api/services/${encodeURIComponent(key)}${q}`, { method: "PUT", body: svc }); } catch (e) { r = { ok: false }; }
  if (r.status === 409) { toast("같은 이름의 예배가 이미 있어요. 이름이나 날짜를 조금 다르게 적어 주세요"); return; }
  if (!r.ok) { toast("저장하지 못했어요. 자막 스튜디오가 켜져 있는지 봐 주세요"); return; }
  if (r.data.kept) toast("같은 이름의 전 예배는 「불러오기 → 저장본」에 남겨 뒀어요");
  savedKey = key;
  try { localStorage.setItem("cs.last", key); } catch (e) {}
}
const AFTER_BUILD = [];   // AI가 만든 초안을 화면에 올리기 전에 마무리할 것(우리 교회 전용은 local.js)
async function finishBuild(s) { for (const f of AFTER_BUILD) { try { await f(s); } catch (e) { /* 마무리를 못 해도 초안은 쓴다 */ } } return s; }
/* 예배 하나를 화면에 올린다(새로 만들기·불러오기·저장본). key가 없으면 새 예배 */
async function useService(next, key = null, pick = null) {
  if (!next.screen) next.screen = key ? "camera" : screenPick() || "camera";
  clearTimeout(saveTimer); await saving; fillNotes = []; serOpen = false;
  svc = next; savedKey = key; slidesCache = {}; selId = pick;   // 고르지 않으면 빈칸 채우기 화면부터
  $("#svcTitle").value = svc.title || ""; $("#svcDate").value = svc.date || "";
  resetHistory(); if (!key) queueSave();
  await select(selId);
}

/* ---------- 사이드바 ---------- */
function itemTitle(it) {
  if (it.kind === "bible") return it.ref || "성경 말씀";
  if (it.kind === "label") return [it.label, it.text].filter(Boolean).join(" ") || "순서 자막";
  if (it.kind === "title") return it.text || "설교 제목";
  if (it.kind === "cover") return it.mode === "outro" ? `마침 · ${it.text || "한 주간 승리하세요"}` : `대기 · ${it.text || svc?.title || "예배"}`;
  if (it.kind === "page") return it.title || "전체화면 글";
  if (it.kind === "sermon") return it.title || "설교 자막";
  if (it.kind === "prayer") return it.title || "기도 명단";
  if (it.kind === "video") return it.title || "영상";
  if (it.kind === "picture") return it.title || ((it.pics || []).length ? `그림 ${(it.pics || []).length}장` : "그림 장");
  return it.title || "찬양";
}
function renderItems() {
  const ol = $("#items");
  ol.innerHTML = svc.items.map((it, i) => {
    const n = slidesCache[it.id]?.length;
    return `<li class="item k-${it.kind} ${it.id === selId ? "sel" : ""} ${it.enabled === false ? "off" : ""}" draggable="true" data-id="${it.id}">
      <span class="num">${i + 1}</span><i class="kind ${it.kind}"></i>
      <div class="meta"><div class="t">${esc(itemTitle(it))}</div><div class="s">${KINDS[it.kind].name}${n != null ? ` · ${n}장` : ""}</div></div>${needsText(it) ? '<span class="need" title="가사·본문을 넣어야 해요"></span>' : ""}</li>`;
  }).join("");
  $("#itemCount").textContent = svc.items.length ? `${svc.items.length}개` : "";
  if (!svc.items.length) ol.innerHTML = `<li class="none">아직 항목이 없어요</li>`;
  if (typeof renderReady === "function") renderReady();
  renderScreenChip();
  if (!document.activeElement?.dataset?.fill) renderFill();
  renderDesign();
  $$(".item", ol).forEach((li) => {
    li.onclick = () => select(li.dataset.id);
    li.ondragstart = (e) => { e.dataTransfer.setData("text/plain", li.dataset.id); li.style.opacity = .4; };
    li.ondragend = () => (li.style.opacity = "");
    li.ondragover = (e) => { e.preventDefault(); li.classList.add("drag-over"); };
    li.ondragleave = () => li.classList.remove("drag-over");
    li.ondrop = (e) => {
      e.preventDefault(); li.classList.remove("drag-over");
      const from = svc.items.findIndex((x) => x.id === e.dataTransfer.getData("text/plain"));
      if (from < 0 || svc.items[from].id === li.dataset.id) return;
      const [m] = svc.items.splice(from, 1);
      svc.items.splice(svc.items.findIndex((x) => x.id === li.dataset.id), 0, m);
      renderItems(); persist();
    };
  });
}

const needsText = (it) => !!(typeof lacks === "function" && lacks(it));   // 빠진 것 기준은 board.js 하나로

/* ---------- 편집 ---------- */
let advOpen = false;
const cur = () => svc.items.find((x) => x.id === selId);
/* 새 항목 자리: 고른 항목 다음, 고른 것이 없으면 마침 화면 앞 */
function addAt() { const i = svc.items.findIndex((x) => x.id === selId); if (i >= 0) return i + 1; const e = svc.items.findIndex((x) => x.kind === "cover" && x.mode === "outro"); return e >= 0 ? e : svc.items.length; }
let peek = null;   // 빈칸 채우기에서 지금 적고 있는 항목(오른쪽 미리보기용)
const shown = () => cur() || svc.items.find((x) => x.id === peek);
function seg(name, value, options) {
  return `<div class="seg" data-opt="${name}">${options.map(([v, l]) => `<button data-v="${v}" class="${value === v ? "on" : ""}">${l}</button>`).join("")}</div>`;
}
function renderEditor() {
  const it = cur(), ed = $("#editor");
  if (!it) {
    const inside = svc.items.length || svc.open;   // open: 빈 순서로 시작한 예배(첫 화면으로 돌아가지 않게)
    $("#work").classList.toggle("home", !inside); $("#work").classList.toggle("filling", !!inside);
    if (inside) renderBlanks(ed); else renderHome(ed);
    return;
  }
  $("#work").classList.remove("home", "filling");
  const k = KINDS[it.kind];
  let fields = "";
  const ai = it.ai;
  if (it.kind === "lyrics") fields = `
    <div class="field libfind"><span>곡 찾기 <em>${esc(SONG.hint)}</em></span>
      <div class="libfind-row"><input id="songQ" placeholder="${esc(SONG.example)}" spellcheck="false" aria-label="찬송가 번호나 곡 제목"><button class="btn ghost" id="songGo">찾기</button></div>
      <div class="lib-hits" id="songHits"></div><small class="lc-msg" id="songMsg" role="alert"></small></div>
    <label class="field"><span>곡 제목</span><input data-f="title" value="${esc(it.title)}" placeholder="예: 주님을 더욱 알기 원하네"></label>
    ${isFull() ? `<div class="field"><span>화면에 보일 것</span>${seg("show", it.show || "", [["", "가사"], ["score", "악보"]])}${it.show === "score" ? `<div class="score-row">${(it.pics || []).length ? `<div class="score-pics">${it.pics.map((p, i) => `<span><img src="/picture/${encodeURIComponent(p.name)}" alt="악보 ${i + 1}"><button data-scoreout="${i}" title="이 장 빼기" aria-label="악보 ${i + 1}장 빼기">✕</button></span>`).join("")}</div>` : ""}
      <button class="btn ghost" id="btnScore">${(it.pics || []).length ? "악보 바꾸기…" : "악보 넣기…"}</button><small class="hint">교회가 가지고 있는 악보 파워포인트(.ppt·.pptx)나 PDF, 그림을 넣으세요.</small></div>` : ""}</div>` : ""}
    ${!ai && (it.text || "").trim() ? `<div class="field"><span>진행</span><button class="link" id="flowMake">부르는 순서 적기</button> <small class="hint">악보에 적힌 「(A1-B)x2-C」 같은 순서대로 가사를 펼쳐요</small></div>` : ""}
    ${ai ? `<div class="field"><span>진행 <em style="font-style:normal;color:var(--text-3)">${ai.order_text ? `악보 표시: ${esc(ai.order_text)}` : "악보에서 읽은 순서"}</em></span>
      <div class="flow"><input id="flowInput" value="${esc(ai.order.join(" "))}" spellcheck="false"></div>
      <div class="secs">${ai.sections.map((x) => `<span title="${esc(x.lines.join(" / "))}"><b>${esc(x.name)}</b> ${esc((x.lines[0] || "").slice(0, 12))}</span>`).join("")}</div>
      <small class="hint">악보에 적힌 그대로 적어도 돼요. 예: A B C · (A1-B)x2-A2x2-Cx3</small></div>
      ${ai.uncertain?.length ? `<div class="uncertain"><b>악보에서 읽기 어려웠던 줄 — 확인해 주세요</b>${ai.uncertain.map(esc).join("<br>")}</div>` : ""}` : ""}
    <label class="field"><span>가사</span><textarea data-f="text" placeholder="가사를 붙여넣으세요">${esc(it.text)}</textarea>
      <small class="hint">줄을 바꾸고 싶은 자리에서 직접 줄을 바꾸면 그대로 따라요.</small></label>
    <div class="text-tools"><button class="btn tool" id="btnCompare" title="악보나 콘티 가사와 다른 글자를 찾아요">악보와 맞춰 보기</button>${it.checked_score ? `<span class="ok-mark">맞춰 봤어요</span>` : ""}</div>`;
  if (it.kind === "bible") fields = `
    <div class="field"><span>성경 범위</span><div class="libfind-row"><input data-f="ref" value="${esc(it.ref)}" placeholder="예: 역대하 7:14-16" aria-label="성경 범위"><span id="refTools"></span></div><small class="lc-msg" role="alert"></small></div>
    <label class="field"><span>본문</span><textarea data-f="text" placeholder="14 내 이름으로 일컫는 … 15 이제 …">${esc(it.text)}</textarea>
      <small class="hint">${!(it.text || "").trim() && it.ref ? "<b style=\"color:#b36b00\">이 구절 본문을 붙여넣어 주세요.</b> " : ""}교회가 사용 허락을 받은 번역본 본문을 붙여넣어 주세요. 절 번호를 앞에 두면 절마다 장이 넘어가요.</small></label>`;
  if (it.kind === "title") fields = `
    <label class="field"><span>설교 제목</span><input data-f="text" value="${esc(it.text)}"></label>
    <label class="field"><span>아래 작은 글 <em>${fullOf(it).includes("title") ? "본문 | 설교자" : "선택"}</em></span><input data-f="sub" value="${esc(it.sub)}" placeholder="예: 요한복음 3장 16절 | 홍길동 목사"></label>
    ${fullOf(it).includes("title") ? `<label class="field"><span>부제 <em>선택 · 전체화면 제목에만</em></span><input data-f="subtitle" value="${esc(it.subtitle)}"></label>
    <div class="opt"><label class="switch"><input type="checkbox" data-f="full" ${it.full !== false ? "checked" : ""}>첫 장에 전체화면 제목</label></div>` : ""}`;
  if (it.kind === "label") fields = `
    <label class="field"><span>순서</span><input data-f="label" value="${esc(it.label)}" placeholder="예: 대표기도"></label>
    <label class="field"><span>이름</span><input data-f="text" value="${esc(it.text)}" placeholder="예: 홍길동 장로"></label>`;
  const ready27 = it.kind === "cover" && fullOf(it).includes(it.mode === "outro" ? "bye" : "wait") && !it.video;   // 글과 마크가 그림에 이미 들어 있는 디자인
  if (ready27) fields = `
    <div class="field"><span>화면</span>${seg("mode", it.mode || "intro", [["intro", "대기 (첫 화면)"], ["outro", "마침 (마지막 화면)"]])}</div>
    ${it.mode === "outro" ? `<p class="hint">이 디자인은 인사말과 교회 마크가 그림에 들어 있어요. 적을 것이 없어요.</p>` : `
    ${fullOf(it).includes("news") ? `<label class="field"><span>예배 이름</span><input data-f="text" value="${esc(it.text)}" placeholder="${esc(svc.title || "주일예배")}"></label>` : ""}
    <label class="field"><span>날짜</span><input data-f="sub" value="${esc(it.sub)}" placeholder="${esc(dateText(svc.date))}"></label>`}
    <div class="opts"><div class="opt"><span>배경 영상 <em>디자인 대신</em></span>${bgSelect(it)}</div></div>`;
  else if (it.kind === "cover") fields = `
    <div class="field"><span>화면</span>${seg("mode", it.mode || "intro", [["intro", "대기 (첫 화면)"], ["outro", "마침 (마지막 화면)"]])}</div>
    <label class="field"><span>${it.mode === "outro" ? "인사" : "예배 이름"}</span><input data-f="text" value="${esc(it.text)}" placeholder="${it.mode === "outro" ? "한 주간 승리하세요" : esc(svc.title || "주일예배")}"></label>
    <label class="field"><span>교회 이름</span><input data-f="church" value="${esc(it.church ?? S.church)}" placeholder="교회 이름"></label>
    <label class="field"><span>작은 글 <em>선택</em></span><input data-f="sub" value="${esc(it.sub)}" placeholder="예: 2026년 12월 6일 · 오전 11시"></label>
    <div class="opts">
      <div class="opt"><span>교회 마크</span>${S.logo ? `<label class="switch"><input type="checkbox" data-f="logo" ${it.logo !== false ? "checked" : ""}>넣기</label>`
        : `<button class="btn ghost" id="btnLogoHere">교회 마크 넣기…</button>`}</div>
      <div class="opt"><span>배경</span>${seg("cover_style", it.cover_style || "deep", Object.entries(COVER_STYLES))}</div>
      <div class="opt"><span>배경 영상 <em>선택</em></span>${bgSelect(it)}</div>
    </div>`;
  if (it.kind === "page") fields = `
    <label class="field"><span>머리 제목</span><input data-f="title" value="${esc(it.title)}" placeholder="예: 교회 소식 · 사도신경"></label>
    ${fullOf(it).includes("cover") && (it.title || "").includes("소식") ? `<label class="field"><span>표지 날짜</span><input data-f="sub" value="${esc(it.sub)}" placeholder="${esc(dateText(svc.date))}"></label>
    <div class="opt"><label class="switch"><input type="checkbox" data-f="cover_first" ${it.cover_first !== false ? "checked" : ""}>첫 장에 표지</label></div>` : ""}
    <label class="field"><span>내용</span><textarea data-f="text" placeholder="애찬: 홍길동·김철수 집사&#10;장소: 1교구(301호), 2교구(208호)">${esc(it.text)}</textarea>
      <small class="hint">「항목: 내용」으로 쓰면 줄이 넘어갈 때 「:」 뒤에 맞춰 들여써요. 넘치면 다음 장으로 넘기고, 「---」 줄로 직접 장을 나눌 수도 있어요.</small></label>`;
  if (it.kind === "sermon") fields = `
    <label class="field"><span>이름 <em>왼쪽 목록에 보이는 이름</em></span><input data-f="title" value="${esc(it.title)}" placeholder="예: 말씀 · 우리는 청지기입니다"></label>
    <label class="field"><span>원고</span><textarea data-f="text" style="min-height:260px" placeholder="야고보서 4:13 들으라 너희 중에 말하는 자들아…&#10;&#10;1. 우리는 시간과 물질의 청지기로 살아야 합니다&#10;&#10;Q. 나의 주인은 누구입니까?&#10;&#10;주어가 바뀔 때&#10;인생의 주인이 바뀝니다">${esc(it.text)}</textarea>
      <small class="hint">빈 줄로 장을 나눠요. 「야고보서 4:13 …」·「(약 4:13) …」은 본문 구절(장절 꼬리표), 「1. …」은 대지(한 줄을 최대한 채우고 넘김), 「Q. …」는 질문, 나머지는 두 줄씩 강조 글. 사진은 「그림 장」 항목을 사이에 넣으세요.</small></label>`;
  if (it.kind === "prayer") fields = `
    <label class="field"><span>제목</span><input data-f="title" value="${esc(it.title)}" placeholder="예: 연약한 지체를 위한 기도"></label>
    <label class="field"><span>명단</span><textarea data-f="text" placeholder="김새빛 집사님 허리 수술 회복&#10;임하늘 권사님(이소망 집사님 어머님) 항암 치료&#10;이름 | 기도 제목">${esc(it.text)}</textarea>
      <small class="hint">「집사님·권사님·청년」 같은 말까지를 이름으로 보고 색을 나눠요. 잘못 나뉘면 이름 뒤에 「 | 」를 넣어 주세요. 되도록 한 장에 넣고, 글자는 56pt 아래로 줄이지 않아요.</small></label>`;
  if (it.kind === "video") fields = `
    <label class="field"><span>이름 <em>왼쪽 목록에 보이는 이름</em></span><input data-f="title" value="${esc(it.title)}" placeholder="예: 인트로 · 광고 영상"></label>
    <div class="opts"><div class="opt"><span>영상</span>${bgSelect(it)}</div>
      <div class="opt"><span>재생</span>${seg("play", it.play || "once", [["once", "한 번 (끝 장면에서 멈춤)"], ["loop", "계속 반복"]])}</div>
      <div class="opt"><label class="switch"><input type="checkbox" data-f="sound" ${it.sound !== false ? "checked" : ""}>영상 소리 켜기</label></div></div>`;
  if (it.kind === "picture") fields = `
    <label class="field"><span>이름 <em>선택</em></span><input data-f="title" value="${esc(it.title)}" placeholder="예: 설교 사진"></label>
    <div class="field"><span>그림 <em>한 장에 한 그림 · 순서대로</em></span>
      <div class="pic-list">${(it.pics || []).map((p, i) => `<div class="pic-row" data-i="${i}"><img src="/picture/${encodeURIComponent(p.name)}" alt="">
        <input data-cap="${i}" value="${esc(p.caption || "")}" placeholder="장 이름 (예: 폴 에스트리지)">
        <button class="btn ghost icon-only" data-mv="-1" title="위로">↑</button><button class="btn ghost icon-only" data-mv="1" title="아래로">↓</button><button class="btn ghost icon-only danger" data-out title="빼기">✕</button></div>`).join("")}</div>
      <button class="btn ghost" id="btnPics">그림 넣기…</button>
      <small class="hint">JPG·PNG를 1920×1080으로 맞춰 넣어요. PDF는 쪽마다 한 장이 돼요. 악보처럼 장마다 그림인 파워포인트는 그대로, 글로 만든 파워포인트는 PDF로 저장해 넣으세요. 화면 비율이 다른 그림(세로 사진)은 같은 사진을 흐리게 깔고 가운데에 온전히 보여요. ProPresenter에는 슬라이드 안 그림으로 들어가 방송 PC 썸네일에도 보여요.</small></div>`;
  const layoutOpt = ["lyrics", "bible", "sermon"].includes(it.kind) && !isFull()
    ? `<div class="opt"><span>자리</span>${seg("layout", it.layout || "center", it.kind === "lyrics"
        ? [["center", "아래 2줄"], ["left", "왼쪽"], ["right", "오른쪽"], ["middle", "가운데 2줄"]]
        : [["center", "가운데 아래"], ["left", "왼쪽 아래"]])}</div>` : "";
  const titleOpt = it.kind === "lyrics"
    ? `<div class="opt"><label class="switch"><input type="checkbox" data-f="title_first" ${it.title_first ? "checked" : ""}>첫 장에 곡 제목</label></div>
       <div class="opt"><label class="switch" title="단락 이름이 [1] [1절] [V1] [Verse 1]인 절의 첫 장에 「1. 」"><input type="checkbox" data-f="verse_numbers" ${it.verse_numbers ? "checked" : ""}>찬송가 절 번호</label>
         <label class="switch" title="곡 끝에 한 번만"><input type="checkbox" data-f="amen" ${it.amen ? "checked" : ""}>끝에 아멘</label></div>
       <div class="opt"><span>배경 영상 <em>선택</em></span>${bgSelect(it)}</div>` : "";
  const hasBar = !["cover", "page", "picture", "prayer", "video"].includes(it.kind);
  const fullSets = Object.entries(CHURCH.sets).filter(([k]) => fullKinds(k).includes(it.kind));
  const designOpt = ["cover", "page", "prayer"].includes(it.kind) && fullSets.length ? `<div class="opt"><span>화면 디자인</span><select class="bar-select" id="barSelect"><option value="">기본 (${esc(styleName(S.bar_style))})</option>
        ${fullSets.map(([k, c]) => `<option value="church:${k}" ${it.bar === "church:" + k ? "selected" : ""}>${esc(c.name)} · ${esc(c.sub)}</option>`).join("")}</select></div>` : "";
  const joinOpt = svc.items.indexOf(it) > 0 ? `<div class="opt"><label class="switch" title="ProPresenter에서 앞 항목과 이어진 파일 하나가 돼요"><input type="checkbox" data-f="join" ${it.join ? "checked" : ""}>앞 항목과 한 파일로 묶기</label></div>` : "";
  const lookOpt = it.look_set && !it.look ? `<div class="opt"><span>첫 장 룩 <em>예배 양식에서 정함</em></span><span class="opt-r">${esc(it.look_set.name)}<button class="btn ghost" id="lookOff">빼기</button></span></div>` : (S.looks?.list || []).length ? `<div class="opt"><span>첫 장 룩</span><select class="bar-select" data-f="look">
      <option value="">기본 (${esc(lookName(defaultLook(it.kind)) || "넣지 않음")})</option><option value="none" ${it.look === "none" ? "selected" : ""}>넣지 않음</option>
      ${S.looks.list.map((l) => `<option value="${esc(l.uuid)}" ${it.look === l.uuid ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select></div>` : "";
  const soundOpt = `<div class="opt"><span>소리 <em>선택</em></span><span class="opt-r"><select class="bar-select" data-f="audio">
      <option value="">없음</option>${SOUNDS.map((x) => `<option ${it.audio === x ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>
      <button class="btn ghost icon-only" id="btnSound" title="소리 파일 넣기">＋</button></span></div>
    ${it.audio && it.kind === "label" ? `<div class="opt"><span>소리 나오는 때</span>${seg("audio_at", it.audio_at || "first", [["first", "첫 장에서"], ["next", "같은 화면 한 장 더 넣고"], ["blank", "빈 장에서 (특송 반주)"]])}</div>` : ""}`;
  ed.innerHTML = `
    <button class="link back" id="btnBack">← 빈칸 채우기로</button>
    <div class="ed-head"><i class="kind ${it.kind}"></i><div><h1>${k.name}</h1><div class="sub">${k.sub}</div></div></div>
    ${fields}
    <details class="adv" ${advOpen ? "open" : ""}><summary>모양과 동작</summary><div class="opts">${layoutOpt}${titleOpt}
      ${hasBar ? `<div class="opt"><span>자막바</span><select class="bar-select" id="barSelect"><option value="">기본 (${esc(styleName(S.bar_style))})</option>
        <optgroup label="우리 교회">${Object.entries(CHURCH.sets).map(([k, c]) => `<option value="church:${k}" ${it.bar === "church:" + k ? "selected" : ""}>${esc(c.name)} · ${esc(c.sub)}</option>`).join("")}</optgroup>
        <optgroup label="스튜디오 디자인">${Object.entries(BARSTYLES).map(([k, v]) => `<option value="${k}" ${it.bar === k ? "selected" : ""}>${esc(v)}</option>`).join("")}</optgroup></select></div>${altOpt(it)}` : ""}
      ${designOpt}${lookOpt}${it.kind === "video" ? "" : soundOpt}${joinOpt}
    </div></details>
    <div class="ed-foot">
      <label class="switch"><input type="checkbox" data-f="enabled" ${it.enabled !== false ? "checked" : ""}>이번 주에 쓰기</label>
      <div><button class="btn ghost" id="btnDup">복제</button><button class="btn ghost danger" id="btnDel">삭제</button></div>
    </div>`;
  $("#btnBack").onclick = () => select(null);
  $(".adv", ed).ontoggle = (e) => (advOpen = e.target.open);
  $$("[data-f]", ed).forEach((el) => {
    el.oninput = el.onchange = () => {
      it[el.dataset.f] = el.type === "checkbox" ? el.checked : el.value;
      if (el.dataset.f === "enabled" || el.dataset.f === "text") renderItems();
      else $(`.item[data-id="${it.id}"] .t`).textContent = itemTitle(it);
      schedulePreview(); persist();
    };
  });
  $$(".seg[data-opt]", ed).forEach((g) => $$("button", g).forEach((b) => (b.onclick = () => {
    $$("button", g).forEach((x) => x.classList.toggle("on", x === b));
    it[g.dataset.opt] = b.dataset.v || undefined; schedulePreview(); persist();
  })));
  if ($("#barSelect")) $("#barSelect").onchange = (e) => { it.bar = e.target.value || undefined; it.bar_alt = undefined; schedulePreview(); persist(); renderEditor(); };
  if ($("#altSelect")) $("#altSelect").onchange = (e) => { it.bar_alt = e.target.value || undefined; schedulePreview(); persist(); };
  // 다시 그려야 하는 선택(화면 종류·자리·소리)은 편집 칸도 새로
  $$(".seg[data-opt]", ed).forEach((g) => { if (["mode", "layout", "audio_at"].includes(g.dataset.opt)) $$("button", g).forEach((b) => b.addEventListener("click", () => renderEditor())); });
  const au = $("[data-f=audio]", ed); if (au) au.addEventListener("change", () => renderEditor());
  if ($("#btnSound")) $("#btnSound").onclick = () => pickFile(".mp3,.wav,.m4a,.aif,.aiff", async (f) => {
    const fd = new FormData(); fd.append("file", f);
    const r = await fetch("/api/sounds", { method: "POST", body: fd }); const d = await r.json();
    if (!r.ok) { toast(d.error); return; }
    SOUNDS = (await api("/api/sounds")).data || []; it.audio = d.name; persist(); renderEditor(); toast("소리를 넣었어요");
  });
  if ($("#btnLogoHere")) $("#btnLogoHere").onclick = uploadLogo;
  if ($("[data-opt=show]", ed)) $$("[data-opt=show] button", ed).forEach((b) => b.addEventListener("click", async () => { if (it.show === "score" && !(it.pics || []).length && LOCAL.score) await LOCAL.score(it); renderItems(); renderEditor(); schedulePreview(); }));
  $$("[data-scoreout]", ed).forEach((b) => (b.onclick = () => { it.pics.splice(+b.dataset.scoreout, 1); persist(); renderEditor(); renderItems(); schedulePreview(); }));
  if ($("#btnScore")) $("#btnScore").onclick = () => { const f = document.createElement("input"); f.type = "file"; f.multiple = true; f.accept = ".ppt,.pptx,.pdf,.jpg,.jpeg,.png,.webp";
    f.onchange = async () => { const got = []; $("#btnScore").disabled = true; $("#btnScore").textContent = "읽는 중이에요…";
      for (const file of f.files) { const fd = new FormData(); fd.append("file", file); fd.append("white", "1"); const r = await fetch("/api/pictures", { method: "POST", body: fd }), d = await r.json(); if (!r.ok) { toast(d.error); continue; } (d.pics || [d]).forEach((x) => got.push({ name: x.name, caption: x.caption })); }
      if (got.length) { it.pics = got; persist(); toast(`악보 ${got.length}장을 넣었어요`); } renderEditor(); renderItems(); schedulePreview(); }; f.click(); };
  if ($("#lookOff")) $("#lookOff").onclick = () => { delete it.look_set; persist(); renderEditor(); };
  if ($("#btnVideo")) $("#btnVideo").onclick = () => uploadVideo(it);
  if ($("#btnPics")) $("#btnPics").onclick = () => {
    const f = document.createElement("input"); f.type = "file"; f.multiple = true; f.accept = ".jpg,.jpeg,.png,.webp,.pdf,.ppt,.pptx";
    f.onchange = async () => {
      it.pics = it.pics || [];
      for (const file of f.files) {
        const fd = new FormData(); fd.append("file", file);
        const r = await fetch("/api/pictures", { method: "POST", body: fd }); const d = await r.json();
        if (!r.ok) { toast(d.error); continue; }
        (d.pics || [d]).forEach((x) => it.pics.push({ name: x.name, caption: x.caption }));
      }
      persist(); renderEditor(); renderItems(); schedulePreview(); toast("그림을 넣었어요");
    };
    f.click();
  };
  $$("[data-cap]", ed).forEach((x) => (x.oninput = () => { it.pics[+x.dataset.cap].caption = x.value; schedulePreview(); persist(); }));
  $$(".pic-row", ed).forEach((row) => {
    const i = +row.dataset.i;
    $$("[data-mv]", row).forEach((b) => (b.onclick = () => { const j = i + +b.dataset.mv; if (j < 0 || j >= it.pics.length) return;
      [it.pics[i], it.pics[j]] = [it.pics[j], it.pics[i]]; persist(); renderEditor(); schedulePreview(); }));
    $("[data-out]", row).onclick = () => { it.pics.splice(i, 1); persist(); renderEditor(); renderItems(); schedulePreview(); };
  });
  if ($("#songGo")) { $("#songGo").onclick = () => findSong(it); $("#songQ").onkeydown = (e) => { if (e.key === "Enter" && !e.isComposing) findSong(it); }; }
  if ($("#btnCompare")) $("#btnCompare").onclick = () => openCompare(it);
  if ($("#flowInput")) $("#flowInput").onchange = async (e) => {
    const names = new Set(it.ai.sections.map((x) => x.name));
    const order = expandFlow(e.target.value, names);
    const bad = order.filter((x) => !names.has(x));
    if (bad.length) { toast(`없는 단락: ${bad.join(", ")}`); return; }
    const r = await api("/api/ai/song_text", { method: "POST", body: { song: { sections: it.ai.sections }, order } });
    it.ai.order = order; it.text = r.data.text; renderEditor(); schedulePreview(); persist(); toast("진행대로 가사를 다시 펼쳤어요");
  };
  if ($("#flowMake")) $("#flowMake").onclick = () => { it.ai = { ...sectionsOf(it.text), own: true }; persist(); renderEditor(); $("#flowInput").focus(); };
  $("#btnDel").onclick = () => {
    const i = svc.items.indexOf(it); svc.items.splice(i, 1);
    selId = svc.items[Math.min(i, svc.items.length - 1)]?.id || null; persist(); select(selId); toastUndo(`「${itemTitle(it)}」을 지웠어요`);
  };
  $("#btnDup").onclick = () => {
    const c = { ...structuredClone(it), id: uid() }; svc.items.splice(svc.items.indexOf(it) + 1, 0, c);
    select(c.id); persist();
  };
}

/* 「(A1-B)x2-A2x2-Bx3」 → A1 B A1 B A2 A2 B B B. 전주·간주처럼 가사가 없는 것은 건너뜀 */
function expandFlow(text, names) {
  const s = text.replace(/[×✕*]/g, "x"), known = [...names].sort((a, b) => b.length - a.length); let i = 0;
  const times = () => { const m = s.slice(i).match(/^\s*x\s*(\d{1,2})/i); if (!m) return 1; i += m[0].length; return +m[1]; };
  const read = () => { const out = []; while (i < s.length) {
    if (s[i] === ")") { i++; break; }
    if (s[i] === "(") { i++; const g = read(); for (let n = times(); n > 0; n--) out.push(...g); continue; }
    if (/[\s,·\-–→/|]/.test(s[i])) { i++; continue; }
    let name = known.find((k) => s.slice(i, i + k.length).toLowerCase() === k.toLowerCase() && !/[0-9'가-힣]/.test(s[i + k.length] || ""));
    if (name) i += name.length; else { name = s.slice(i).match(/^[^\s,·\-–→()/|]+?(?=x\d|[\s,·\-–→()/|]|$)/i)?.[0] || s[i]; i += name.length; }
    if (!names.has(name)) {   // V1·C·B·1절·후렴처럼 줄여 적은 것 → 가사에 붙은 이름
      const m = name.match(/^(v|verse|c|chorus|b|bridge|pc|p|후렴|절)?\s*(\d*)\s*(절)?$/i), full = m && { v: "Verse", verse: "Verse", c: "Chorus", chorus: "Chorus", 후렴: "Chorus", b: "Bridge", bridge: "Bridge", pc: "Pre-Chorus", p: "Pre-Chorus" }[(m[1] || (m[3] ? "v" : "")).toLowerCase()];
      const hit = full && [`${full} ${m[2]}`.trim(), full, `${full} 1`].find((k) => names.has(k)); if (hit) name = hit; }
    const n = times(); if (/^(intro|inter|interlude|outro|ending|전주|간주|후주|ins?t?\.?)$/i.test(name) && !names.has(name)) continue;
    for (let k = 0; k < n; k++) out.push(name); }
    return out; };
  return read();
}
/* 가사 글 → 단락. [V1] 같은 이름이 있으면 그 이름, 없으면 빈 줄로 나뉜 덩이마다 A, B, C(같은 덩이는 하나) */
function sectionsOf(text) {
  const secs = [], order = [], named = /^\s*\[[^\]]+\]\s*$/m.test(text); let last = null;
  text.split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean).forEach((b) => { const m = b.match(/^\[([^\]]+)\]\s*\n?([\s\S]*)$/), lines = (m ? m[2] : b).split("\n").map((x) => x.trim()).filter(Boolean);
    if (named && !m && last) { if (!last.done) last.lines.push(...lines); return; }
    const key = lines.join("|"), old = secs.find((x) => (named ? x.name === m?.[1] : x.lines.join("|") === key));
    if (old) { last = { done: true, lines: [] }; order.push(old.name); return; }
    last = { name: m ? m[1] : String.fromCharCode(65 + secs.length % 26) + (secs.length > 25 ? "2" : ""), lines }; secs.push(last); order.push(last.name); });
  return { sections: secs, order, order_text: "", uncertain: [] };
}

/* 곡 찾기: 찾는 곳을 SONG.from에 더한다(우리 교회 전용 찬송가·CCM은 local.js). 하나 = async (찾는 말) → [{ name, from, load }] */
const SONG = { hint: "찬송가 번호나 곡 제목", example: "예: 456  ·  은혜", more: null,
  from: [async (q) => ((await api(`/api/library/find?q=${encodeURIComponent((q.match(/^(?:새?찬송가\s*)?(\d{1,3})(?=\s|장|$)/) || [0, q])[1])}`)).data || []).map((h) => ({ name: h.name, from: h.library,
    load: async () => { const x = await api("/api/library/lyrics", { method: "POST", body: { path: h.path } }); return x.ok ? { title: x.data.title, text: x.data.text } : { error: x.data?.error }; } }))] };
async function findSong(it) {
  const q = $("#songQ").value.trim(), box = $("#songHits"), msg = $("#songMsg"); if (!q) { $("#songQ").focus(); return; }
  msg.textContent = ""; box.innerHTML = `<small class="hint">찾는 중이에요…</small>`;
  showSongs(it, (await Promise.all(SONG.from.map((f) => f(q).catch(() => [])))).flat(), q);
}
function showSongs(it, hits, q, more = SONG.more) {
  const box = $("#songHits"), msg = $("#songMsg"); if (!box) return;
  box.innerHTML = hits.map((h, i) => `<button data-hit="${i}"><b>${esc(h.name)}</b><small>${esc(h.from)}</small></button>`).join("")
    + (more ? `<button class="more-src" data-more><b>${esc(more.label)}</b></button>` : "") || `<small class="hint">찾지 못했어요. 가사를 아래에 붙여넣어 주세요.</small>`;
  if (!hits.length && more) msg.textContent = "라이브러리에는 없는 곡이에요.";
  $$("[data-hit]", box).forEach((b) => (b.onclick = async () => {
    b.disabled = true; const x = await hits[+b.dataset.hit].load();
    if (x.error || !x.text) { b.disabled = false; msg.textContent = x.error || "가사를 꺼내지 못했어요."; return; }
    const { note, ...patch } = x, had = (it.text || "").trim();
    Object.assign(it, patch); delete it.tweaks; delete it.tweaks_full; delete it.ai; delete it.checked_score;
    persist(); renderEditor(); renderItems(); schedulePreview(); (had ? toastUndo : toast)(note || `「${it.title}」 가사를 넣었어요`);
  }));
  if (more) $("[data-more]", box).onclick = async (e) => {
    e.currentTarget.disabled = true; msg.textContent = "";
    const r = await more.find(q); if (r.error) { e.target.closest("button").disabled = false; msg.textContent = r.error; return; }
    showSongs(it, r.hits, q, null); if (!r.hits.length) msg.textContent = "인터넷에서도 찾지 못했어요. 가사를 붙여넣어 주세요.";
  };
}

/* ---------- 새 예배: 시작하는 길을 한곳에 ---------- */
const HOME = { cards: null };   // 이번 주 예배 카드(우리 교회 전용은 local.js가 넣음)
const START = [
  { t: "주보·악보로 만들기", s: "파일을 넣으면 AI가 순서와 가사를 채워요", go: () => openEasy() },
  { t: "지난 예배 순서 이어받기", s: "순서와 디자인만 가져오고 내용은 비워요", go: () => openCopy() },
  { t: "빈 순서로 시작", s: "항목을 하나씩 직접 넣어요", go: async () => { await useService({ ...blankService(), open: true }); closeSheets(); $("#btnAdd").click(); } },
];
function renderStart(box) {
  box.innerHTML = START.map((x, i) => `<button data-start="${i}"><b>${esc(x.t)}</b><small>${esc(x.s)}</small></button>`).join("");
  $$("[data-start]", box).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); START[+b.dataset.start].go(); }));
}
function openStart() { closeSheets(); if (HOME.cards) { useService(blankService()); return; } $("#startBody").innerHTML = `<p class="pane-lead">지금 예배는 저장돼 있어요. 「불러오기」에서 언제든 다시 열 수 있어요.</p><div class="group-label">어디에 띄우나요?</div><div class="screen-cards" id="startScreen"></div><div class="group-label">어떻게 시작할까요?</div><div class="start-cards"></div>`;
  const go = (k) => { if (k) { screenNow = k; api("/api/settings", { method: "PUT", body: { screen_pick: k } }); S.screen_pick = k; } screenCards($("#startScreen"), screenPick() || "camera", go); }; go();
  renderStart($("#startBody .start-cards")); openSheet("#startSheet"); }
async function openCopy() {
  closeSheets(); openSheet("#startSheet"); const box = $("#startBody"), r = await api("/api/services");
  box.innerHTML = `<p class="pane-lead">순서와 디자인을 이어받을 예배를 고르세요. 지난주 이름이나 가사가 남아 화면에 나가지 않게, 내용은 비우고 가져와요.</p>
    <div class="group">${(r.data || []).map((x) => `<div class="svc-row still"><span>${esc(x.name)}</span><button class="btn tool" data-copy="${esc(x.name)}">순서 이어받기</button></div>`).join("")
    || `<div class="row"><span>아직 저장한 예배가 없어요</span></div>`}</div>`;
  $$("[data-copy]", box).forEach((b) => (b.onclick = () => copyService(b.dataset.copy, !!b.dataset.all)));
}
async function copyService(name, all) {
  const r = await api(`/api/services/${encodeURIComponent(name)}`); if (!r.ok) { toast("예배를 열지 못했어요"); return; }
  const old = new Date(`${r.data.date}T00:00`), d = new Date(); d.setHours(0, 0, 0, 0);
  if (!isNaN(old)) d.setDate(d.getDate() + ((old.getDay() - d.getDay() + 7) % 7 || 7));
  const date = isNaN(old) ? nextSunday() : `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const keep = ["cover"], items = r.data.items.map((x) => {
    const y = { ...structuredClone(x), id: uid() }; delete y.checked_score; delete y.asked;
    if (/\d+년\s*\d+월\s*\d+일/.test(y.sub || "")) y.sub = y.sub.includes("주일") ? dateText(date).replace("일요일", "주일") : dateText(date);   // 대기 화면·소식 표지 날짜
    if (all || keep.includes(y.kind) || (y.kind === "page" && y.page_center)) return y;   // 사도신경처럼 늘 같은 글은 그대로
    delete y.tweaks; delete y.tweaks_full; delete y.ai;
    if (y.kind === "label") y.text = ""; else if (y.kind === "picture") y.pics = (y.pics || []).filter((p) => /^pray_/.test(p.name)); else { y.text = ""; if (y.kind === "bible") y.ref = ""; if (y.kind === "title") y.sub = y.subtitle = ""; if (y.kind === "lyrics") y.title = ""; }
    return y; });
  await useService({ ...r.data, date, items }); closeSheets(); toast("이번 주 예배로 이어받았어요. 빈 곳을 채워 주세요");
}
const dateText = (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getFullYear()}년 ${d.getMonth() + 1}월 ${d.getDate()}일 ${"일월화수목금토"[d.getDay()]}요일`; };

function bgSelect(it) {
  return `<span class="opt-r"><select class="bar-select" data-f="video"><option value="">${it.kind === "cover" ? "없음 (디자인 그대로)" : it.kind === "video" ? "영상을 골라 주세요" : "없음"}</option>
    ${BGS.map((x) => `<option ${it.video === x ? "selected" : ""}>${esc(x)}</option>`).join("")}</select><button class="btn tool" id="btnVideo" title="가지고 있는 mp4·mov 파일">내 영상 넣기…</button></span>`;
}
function uploadVideo(it) {
  pickFile(".mp4,.mov,.m4v", async (f) => {
    const b = $("#btnVideo"); b.disabled = true;
    const x = new XMLHttpRequest(), fd = new FormData(); fd.append("file", f);
    x.upload.onprogress = (e) => { b.textContent = `넣는 중 ${Math.round(e.loaded / e.total * 100)}%`; };
    x.onloadend = async () => {
      let d = {}; try { d = JSON.parse(x.responseText); } catch (e) {}
      if (x.status !== 200) { b.disabled = false; b.textContent = "내 영상 넣기…"; toast(d.error || "영상을 넣지 못했어요"); return; }
      BGS = (await api("/api/backgrounds")).data || []; it.video = d.name; if (it.kind === "video" && !it.title) it.title = f.name.replace(/\.[^.]+$/, "");
      persist(); renderEditor(); renderItems(); schedulePreview(); toast(d.note || "영상을 넣었어요");
    };
    x.open("POST", "/api/backgrounds"); x.send(fd);
  });
}
/* 2027처럼 전체화면까지 갖춘 우리 교회 묶음 */
const fullKinds = (set) => { const f = CHURCH.sets[set]?.full || []; return [...(f.includes("wait") ? ["cover"] : []), ...(f.some((x) => ["news", "creed", "list"].includes(x)) ? ["page"] : []), ...(f.includes("list") ? ["prayer"] : [])]; };
const fullOf = (it) => CHURCH.sets[churchSet(it.bar || S.bar_style)]?.full || [];
const defaultLook = (kind) => (S.looks || {})[kind === "lyrics" ? "lyrics" : kind === "cover" ? "cover" : "other"] || "";
const lookName = (uuid) => (S.looks?.list || []).find((l) => l.uuid === uuid)?.name || "";
function pickFile(accept, cb) {
  const f = document.createElement("input"); f.type = "file"; f.accept = accept;
  f.onchange = () => f.files[0] && cb(f.files[0]); f.click();
}
function uploadLogo() {
  pickFile(".png,.jpg,.jpeg,.webp", async (f) => {
    const fd = new FormData(); fd.append("file", f);
    const r = await fetch("/api/logo", { method: "POST", body: fd }); const d = await r.json();
    if (!r.ok) { toast(d.error); return; }
    S.logo = d.logo; logoVer = Date.now(); slidesCache = {}; fillSettings(); await Promise.all(svc.items.map(loadSlides));
    renderAll(); toast("교회 마크를 넣었어요");
  });
}
let logoVer = Date.now();

/* ---------- 자막바 고르기용 견본(글자가 들어간 모양) ---------- */
const DARK_TEXT = ["light"], SHADOW_TEXT = ["none", "fade", "shade_left"];
function sampleSlide(bar, text) {
  return { bar, texts: [{ x: 160, y: 815, w: 1600, h: 210, size: 72, align: "center", lh: 1.2, font: S.font, text: text || "주님의 은혜가 넘치는\n이 자리에 함께해요",
    color: DARK_TEXT.includes(bar) ? "#1d1d1f" : "#fff", shadow: SHADOW_TEXT.includes(bar) }] };
}
function sampleText() {  // 이번 예배 첫 찬양의 첫 장을 견본 글로
  for (const it of svc?.items || []) {
    const sl = slidesCache[it.id];
    const t = it.kind === "lyrics" && sl?.find((x) => x.texts?.length)?.texts[0].text; if (t) return t;   // 악보만 있는 곡은 건너뜀
  }
  return null;
}

/* ---------- 화면 용도: 카메라 위 자막 | 화면 가득(프로젝터·TV) ----------
   예배마다 하나(svc.screen). 내용은 같고 모양만 달라서 만든 뒤에도 바꿀 수 있다. */
const SCREENS = { camera: { t: "카메라 위 자막", s: "예배를 찍는 영상 아래쪽에 자막바가 올라가요. 방송·유튜브를 하는 교회" },
  full: { t: "화면 가득", s: "프로젝터나 TV에 화면 전체로 띄워요. 카메라 없이 쓰는 교회" } };
let screenNow = null;   // 이번에 고른 것(우리 교회는 늘 카메라부터)
const screenPick = () => screenNow || (HOME.cards ? "camera" : S.screen_pick || "");
const isFull = () => svc?.screen === "full";
const screenOf = () => ({ screen: svc?.screen || "camera", screen_opt: svc?.screen_opt || {}, screen_set: svc?.items.find((x) => isChurch(x.bar))?.bar || "" });
let fullSample = null, fullSampleKey = "";
async function loadFullSamples(opt = {}) {
  const key = JSON.stringify([S.accent, S.font, S.logo, { ...opt, design: undefined }, sampleText()]); if (fullSample && key === fullSampleKey) return fullSample;
  const r = await api("/api/samples", { method: "POST", body: { screen: "full", screen_opt: opt, text: sampleText() } });
  if (r.ok) { fullSample = r.data; fullSampleKey = key; } return fullSample || {};
}
/* 두 장의 카드. 지금 디자인으로 그린 견본이 들어 있어 무엇이 다른지 바로 보인다 */
async function screenCards(box, value, pick) {
  const draw = (f) => { box.innerHTML = Object.entries(SCREENS).map(([k, x]) => `<button class="${value === k ? "on" : ""}" data-screen="${k}" aria-pressed="${value === k}">
      <span class="frame bg-camera">${k === "camera" ? slideHTML(CHURCH.sets[churchSet(S.bar_style)] ? churchSample(churchSet(S.bar_style)) : sampleSlide(S.bar_style)) : f ? slideHTML(f) : ""}</span><span class="tx2"><b>${x.t}</b><small>${x.s}</small></span></button>`).join("");
    $$("[data-screen]", box).forEach((b) => (b.onclick = () => pick(b.dataset.screen))); };
  const at = (m) => m && (m[(svc?.screen_opt || {}).design || (svc?.items.length && screenOf().screen_set) || S.bar_style] || m.glass);
  draw(at(fullSample)); const m = await loadFullSamples(svc?.screen_opt || {}); if (box.isConnected) draw(at(m));
}
function renderScreenChip() {
  const b = $("#btnScreen"); if (!b) return; b.hidden = !svc?.items.length; document.body.classList.toggle("full-screen", isFull());
  b.className = `screen-chip ${isFull() ? "full" : ""}`; b.querySelector("span").textContent = SCREENS[isFull() ? "full" : "camera"].t;
}
async function setScreen(patch) { Object.assign(svc, patch); slidesCache = {}; persist(); renderScreenChip(); await Promise.all(svc.items.map(loadSlides)); renderAll(); if (!$("#review").hidden) { await Promise.all(svc.items.map(rvLoad)); rvRender(); } }
function openScreen() {
  const o = svc.screen_opt || {}, full = isFull();
  $("#screenBody").innerHTML = `<p class="pane-lead">적어 둔 내용은 그대로 두고 화면 모양만 바꿔요. 언제든 다시 바꿀 수 있어요.</p><div class="screen-cards col" id="scrCards"></div>
    ${full ? `<div class="group-label">디자인 <span style="color:var(--text-3)">· 자막바의 색과 선을 화면 전체로 옮긴 모양이에요</span></div><div class="scr-designs" id="scrDesigns"></div>
      <div class="swatch-row" id="scrSw"></div>
      <div class="group-label">글자와 바탕</div><div class="group">
      <div class="row"><span>바탕</span>${seg("scrBack", o.back || "", [["", "디자인에 맞게"], ["light", "밝게"], ["deep", "짙게"]])}</div>
      <div class="row"><span>찬양 가사</span>${seg("scrLines", o.lines || "2", [["2", "한 장에 두 줄"], ["4", "네 줄까지"]])}</div>
      <div class="row"><span>성경 본문</span>${seg("scrVerses", o.verses || "pack", [["pack", "들어가는 만큼"], ["one", "한 절씩"]])}</div>
      ${S.logo ? `<div class="row"><span>교회 마크를 오른쪽 위에</span>${seg("scrLogo", o.logo === false ? "off" : "on", [["on", "넣기"], ["off", "빼기"]])}</div>` : ""}</div>
      ${LOCAL.room ? `<div class="note">화면 가득으로 만든 예배는 방송실로 보내지 않아요. 카메라 화면을 가리게 돼요.</div>` : ""}` : ""}`;
  openSheet("#screenSheet");
  if (full) (async () => {
    const m = await loadFullSamples(o), box = $("#scrDesigns"); if (!box) return;
    const now = o.design || screenOf().screen_set || S.bar_style, nm = (k) => (isChurch(k) ? CHURCH.sets[churchSet(k)].name.replace("2027 ", "") : BARSTYLES[k]);
    box.innerHTML = Object.keys(m).map((k) => `<button class="${k === now ? "on" : ""}" data-design="${k}" aria-pressed="${k === now}"><span class="frame">${slideHTML(m[k])}</span>${esc(nm(k))}</button>`).join("");
    $$("[data-design]", box).forEach((x) => (x.onclick = async () => { await setScreen({ screen_opt: { ...(svc.screen_opt || {}), design: x.dataset.design } }); openScreen(); }));
    $("#scrSw").innerHTML = isChurch(now) ? `<small>교회 디자인은 색이 정해져 있어요</small>` : `<small>대표 색</small>` + SWATCHES.map((c) => `<button class="sw ${c === S.accent.toLowerCase() ? "on" : ""}" style="background:${c};color:${c}" data-acc="${c}" title="${c}"></button>`).join("");
    $$("[data-acc]", $("#scrSw")).forEach((x) => (x.onclick = async () => { await saveSettings({ accent: x.dataset.acc }); openScreen(); }));
  })();
  screenCards($("#scrCards"), svc.screen || "camera", async (k) => { if (k === (svc.screen || "camera")) return; await setScreen({ screen: k }); openScreen(); });
  const F = { scrBack: "back", scrLines: "lines", scrVerses: "verses", scrLogo: "logo" };
  $$("#screenBody .seg[data-opt]").forEach((g) => $$("button", g).forEach((b) => (b.onclick = async () => { const v = b.dataset.v; await setScreen({ screen_opt: { ...(svc.screen_opt || {}), [F[g.dataset.opt]]: g.dataset.opt === "scrLogo" ? v !== "off" : v } }); openScreen(); })));
}

/* ---------- 미리보기 ---------- */
function barUrl(style, tag) {
  return `/bar.png?style=${encodeURIComponent(style)}&accent=${encodeURIComponent(S.accent)}${tag ? "&tag=1" : ""}`;
}
function fontCss(key) { return (FONTS.find((f) => f.key === key) || {}).css || "sans-serif"; }
function slideHTML(s, live) {
  const still = s.still ? `<img class="bar" src="/page.png?kind=church&style=${encodeURIComponent(s.still)}" alt="">` : "";   // 도는 영상의 멈춘 모습
  const clip = s.video || s.under;
  const bg = clip ? (still && !live ? still : live ? `<video class="bgv" src="/bgvideo/${encodeURIComponent(clip)}" autoplay muted loop playsinline></video>` : `<img class="bgv" src="/bgthumb/${encodeURIComponent(clip)}" alt="" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'bgv ph',textContent:'영상'}))">`)
    : s.picture ? `<img class="bar" src="/picture/${encodeURIComponent(s.picture)}" alt="">`
    : s.bg ? `<img class="bar" src="/page.png?kind=${s.bg.kind}&style=${encodeURIComponent(s.bg.style || "")}&accent=${encodeURIComponent(S.accent)}" alt="">` : "";
  const logo = s.logo && S.logo ? `<img class="logo" src="/logo.png?v=${logoVer}" style="left:${s.logo.x}px;top:${s.logo.y}px;width:${s.logo.w}px;height:${s.logo.h}px" alt="">` : "";
  const bar = bg + logo + (s.bar && s.bar !== "none" ? `<img class="bar" src="${barUrl(s.bar, s.tag)}" alt="">` : "");
  const tx = s.texts.map((t) => `<div class="tx ${t.shadow ? "shadow" : ""} ${t.valign === "top" ? "top" : ""}" style="left:${t.x}px;top:${t.y}px;width:${t.w}px;height:${t.h}px;
    font-family:${fontCss(t.font).replaceAll('"', "'")};font-size:${t.size}px;color:${t.color || "#fff"};line-height:${t.lh};text-align:${t.align};
    font-weight:${t.font === "Pretendard-Bold" ? 700 : 800}">${esc(t.text)}</div>`).join("");
  return `<div class="canvas">${bar}${tx}</div>`;
}
async function loadSlides(it) {
  const r = await api("/api/slides", { method: "POST", body: { item: it, ...screenOf() } });
  slidesCache[it.id] = r.data || [];
}
function schedulePreview() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => { const it = shown(); if (!it) return; await loadSlides(it); renderPreview(); renderItems(); }, 220);
}
function renderPreview() {
  const it = shown(), list = (it && slidesCache[it.id]) || [];
  slideIdx = Math.min(slideIdx, Math.max(0, list.length - 1));
  const stage = $("#stage");
  stage.className = `stage bg-${bg}`;
  stage.innerHTML = list.length ? slideHTML(list[slideIdx], true) : `<div class="stage-empty">${it ? "내용을 넣으면 자막이 여기에 보여요" : "자막 미리보기"}</div>`;
  $("#slidePos").textContent = list.length ? `${slideIdx + 1} / ${list.length}장` : "";
  $("#thumbs").innerHTML = list.map((s, i) => `<div class="thumb ${i === slideIdx ? "sel" : ""}" data-i="${i}">
      <div class="frame bg-${bg}">${slideHTML(s)}</div><div class="cap"><b>${esc(s.name)}</b><span>${i + 1}</span></div></div>`).join("");
  $$(".thumb").forEach((t) => (t.onclick = () => { slideIdx = +t.dataset.i; renderPreview(); }));
}

/* ---------- 12/7 출력용 전체보기: 예배 전체 슬라이드를 A4 가로에 9장씩(인쇄·PDF 저장) ---------- */
async function printOverview() {
  const items = svc.items.filter((x) => x.enabled !== false);
  if (!items.length) { toast("내보낼 항목이 없어요"); return; }
  const win = window.open("", "_blank");
  if (!win) { toast("새 창이 막혔어요. 브라우저 팝업 허용을 확인해 주세요"); return; }
  win.document.write("<p style='font:16px sans-serif;padding:20px'>슬라이드를 모으는 중…</p>");
  await Promise.all(items.map((it) => (slidesCache[it.id] ? null : loadSlides(it))));
  const cells = [];
  items.forEach((it, n) => (slidesCache[it.id] || []).forEach((s, i, arr) => cells.push(
    `<div class="cell"><div class="frame bg-black">${slideHTML(s)}</div><div class="pc"><b>${String(n + 1).padStart(2, "0")} ${esc(itemTitle(it))}</b><span>${esc(s.name)} · ${i + 1}/${arr.length}</span></div></div>`)));
  const pages = [];
  for (let i = 0; i < cells.length; i += 9) pages.push(`<section class="pg"><h1>${esc(svc.title || "예배")} · ${esc(svc.date || "")}<span>${i / 9 + 1} / ${Math.ceil(cells.length / 9)}쪽</span></h1><div class="grid">${cells.slice(i, i + 9).join("")}</div></section>`);
  win.document.open();
  win.document.write(`<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>${esc(svcKey())} 출력용</title>
    <link rel="stylesheet" href="${location.origin}/static/app.css"><style>
    @page { size: A4 landscape; margin: 9mm; }
    html, body { background: #fff; height: auto; overflow: visible; }
    body { margin: 0; font-family: -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif; color: #111; }
    .bar-top { position: sticky; top: 0; background: #f2f2f5; padding: 10px 16px; display: flex; gap: 10px; align-items: center; font-size: 14px; }
    .pg { padding: 6mm 4mm; break-after: page; }
    .pg h1 { font-size: 15px; margin: 0 0 4mm; display: flex; justify-content: space-between; font-weight: 700; }
    .pg h1 span { font-weight: 400; color: #666; }
    .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm 5mm; }
    .cell .frame { position: relative; width: 100%; aspect-ratio: 16 / 9; overflow: hidden; container-type: inline-size; background: #000; border-radius: 3px; }
    .pc { display: flex; justify-content: space-between; gap: 6px; font-size: 10.5px; margin-top: 1.5mm; }
    .pc b { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .pc span { color: #555; white-space: nowrap; }
    @media print { .bar-top { display: none; } .cell .frame { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
    </style></head><body><div class="bar-top">슬라이드 ${cells.length}장 · A4 가로 9장씩 <button onclick="print()">인쇄 / PDF로 저장</button></div>${pages.join("")}</body></html>`);
  win.document.close();
}

async function select(id) {
  selId = id; slideIdx = 0; if (!id) peek = svc.items.find((x) => needsText(x))?.id || svc.items[0]?.id || null; renderItems(); renderEditor();
  const it = shown(); if (it && !slidesCache[it.id]) await loadSlides(it);
  renderPreview(); renderItems();
}
function renderAll() { renderItems(); renderEditor(); renderPreview(); }

/* ---------- 설정 ---------- */
function setTab(k) { $$("#setTabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === k)); $$("#settingsSheet section[data-tab]").forEach((x) => (x.hidden = x.dataset.tab !== k)); }
function openSheet(id) { $("#sheetBackdrop").hidden = false; $(id).hidden = false; }
function closeSheets() { $$(".sheet").forEach((s) => (s.hidden = true)); $("#sheetBackdrop").hidden = true; }
async function saveSettings(patch) {
  const r = await api("/api/settings", { method: "PUT", body: patch });
  S = r.data.settings; slidesCache = {}; fillSettings();
  await Promise.all(svc.items.map(loadSlides)); renderPreview(); renderItems();
}
function fillSettings() {
  $("#setChurch").value = S.church; $("#setPP").value = S.pp_folder; $("#setLib").value = S.library;
  $("#setPlFolder").value = S.playlist_folder; $("#setTarget").value = S.target_path; $("#setPcApi").value = S.pc_api || "";
  $("#setFont").innerHTML = FONTS.map((f) => `<option value="${f.key}" ${f.key === S.font ? "selected" : ""}>${f.name}${f.installed ? "" : " (이 컴퓨터에 없음)"}</option>`).join("");
  const custom = !SWATCHES.includes(S.accent.toLowerCase());
  $("#swatches").innerHTML = SWATCHES.map((c) => `<button class="sw ${c === S.accent.toLowerCase() ? "on" : ""}" style="background:${c};color:${c}" data-c="${c}" title="${c}"></button>`).join("")
    + `<label class="sw sw-plus ${custom ? "on" : ""}" title="직접 고르기" style="${custom ? `background:${S.accent};color:${S.accent}` : ""}"><input type="color" class="sw-custom" value="${S.accent}"></label>`;
  $$(".sw").forEach((b) => (b.onclick = () => saveSettings({ accent: b.dataset.c })));
  $(".sw-custom").onchange = (e) => saveSettings({ accent: e.target.value });
  $("#barCards").innerHTML = Object.entries(CHURCH.sets).map(([k, c]) => `<button class="bar-card church ${"church:" + k === S.bar_style ? "on" : ""}" data-k="church:${k}">
      <div class="mini bg-camera">${slideHTML((isFull() && fullSample?.["church:" + k]) || churchSample(k, sampleText()))}</div>${esc(c.name)}</button>`).join("")
    + Object.entries(BARSTYLES).map(([k, name]) => `<button class="bar-card ${k === S.bar_style ? "on" : ""}" data-k="${k}">
      <div class="mini bg-camera">${slideHTML((isFull() && fullSample?.[k]) || sampleSlide(k, sampleText()))}</div>${name}</button>`).join("");
  $$(".bar-card").forEach((b) => (b.onclick = () => pickStyle(b.dataset.k)));
  if ($("#churchSlots")) { $("#churchSlots").innerHTML = slotPanel(); wireSlots($("#churchSlots")); }
  $$("#setMode button").forEach((b) => b.classList.toggle("on", b.dataset.mode === S.export_mode));
  if ($("#setSections")) $("#setSections").checked = !!S.pro_sections;
  $("#setMotion").checked = !!S.bar_motion; $("#setPPApi").value = S.pp_api || "";
  $("#logoPrev").hidden = !S.logo; if (S.logo) $("#logoPrev").src = `/logo.png?v=${logoVer}`;
  $("#btnLogo").textContent = S.logo ? "바꾸기…" : "그림 고르기…";
  const lk = S.looks || {}, opts = (v) => `<option value="">넣지 않음</option>` + (lk.list || []).map((l) => `<option value="${esc(l.uuid)}" ${v === l.uuid ? "selected" : ""}>${esc(l.name)}</option>`).join("");
  $("#setLookLyrics").innerHTML = opts(lk.lyrics); $("#setLookCover").innerHTML = opts(lk.cover); $("#setLookOther").innerHTML = opts(lk.other);
  ["#setLookLyrics", "#setLookCover", "#setLookOther"].forEach((id) => ($(id).disabled = !(lk.list || []).length));
  $("#modeHint").textContent = S.export_mode === "direct"
    ? "이 컴퓨터의 ProPresenter 폴더에 바로 넣어요. 보내기 전에 ProPresenter를 꺼 주세요."
    : "복사용 폴더를 만들어요. 그 안의 ProPresenter 폴더를 방송 PC의 ProPresenter 폴더에 그대로 복사하면 돼요.";
}
function bindSettings() {
  const map = { setChurch: "church", setPP: "pp_folder", setLib: "library", setPlFolder: "playlist_folder", setTarget: "target_path", setFont: "font", setPcApi: "pc_api" };
  Object.entries(map).forEach(([id, key]) => ($("#" + id).onchange = (e) => saveSettings({ [key]: e.target.value })));
  $$("#setMode button").forEach((b) => (b.onclick = () => saveSettings({ export_mode: b.dataset.mode })));
  if ($("#setSections")) $("#setSections").onchange = (e) => saveSettings({ pro_sections: e.target.checked });
  $("#setMotion").onchange = (e) => saveSettings({ bar_motion: e.target.checked });
  $("#btnLogo").onclick = uploadLogo;
  $("#btnLooks").onclick = async () => {
    const addr = $("#setPPApi").value.trim();
    const r = await api(`/api/looks?addr=${encodeURIComponent(addr)}`);
    if (!r.ok) { toast(r.data?.error || "룩을 불러오지 못했어요"); return; }
    S = (await api("/api/settings")).data.settings; fillSettings(); toast(`룩 ${r.data.looks.length}개를 불러왔어요`);
  };
  [["#setLookLyrics", "lyrics"], ["#setLookCover", "cover"], ["#setLookOther", "other"]].forEach(([id, k]) =>
    ($(id).onchange = (e) => saveSettings({ looks: { ...(S.looks || {}), [k]: e.target.value } })));
}

/* ---------- 보내기: 라이브러리에 저장 ---------- */
let expMode = null, expFull = false, expPP = null, expLib = "", expNewLib = false, pptOpt = { text: "text", back: "black", blank: true }, expNames = [];
async function exportFlow() {
  const body = $("#exportBody");
  const items = svc.items.filter((x) => x.enabled !== false);
  await Promise.all(items.filter((x) => !slidesCache[x.id]).map(loadSlides));
  const total = items.reduce((a, x) => a + (slidesCache[x.id]?.length || 0), 0);
  $("#exportFoot").innerHTML = ""; openSheet("#exportSheet");
  body.innerHTML = `<div class="working"><div class="spinner"></div><b>ProPresenter를 찾는 중이에요</b></div>`;
  const r = await api("/api/pp"); expPP = r.data || {};
  const roomOk = LOCAL.room && !isFull();   // 화면 가득은 방송실(카메라 위)로 보내지 않음
  if (expMode === null || expFull !== isFull() || (expMode === "room" && !roomOk)) { expMode = isFull() ? "ppt" : roomOk ? "room" : expPP.found ? "direct" : "folder"; pptOpt.blank = !isFull(); expFull = isFull(); }
  if (!expLib) expLib = expPP.libraries?.includes(expPP.library) ? expPP.library : (expPP.libraries?.[0] || expPP.library || "자막 스튜디오");
  renderExport(items, total);
}
function renderExport(items, total) {
  const body = $("#exportBody"), pp = expPP, direct = expMode === "direct", bundle = expMode === "bundle", ppt = expMode === "ppt";
  const room = LOCAL.room && !isFull() && expMode === "room";
  const kept = $("#preBox")?.innerHTML ? $("#preBox") : null;   // 저장할 곳만 바꿀 때는 점검을 다시 하지 않음
  const libOpts = [...new Set([...(pp.libraries || []), expLib])].filter(Boolean);
  body.innerHTML = `
    <div class="summary"><div><b>${items.length}</b><span>항목</span></div><div><b>${total}</b><span>슬라이드</span></div><div><b>${room ? "방송실" : direct ? "바로" : bundle ? "번들" : ppt ? "PPT" : "폴더"}</b><span>${room ? "맥 + 동기화 폴더" : direct ? "ProPresenter에" : bundle ? "어느 PC든" : ppt ? "파워포인트 파일" : "다른 PC로"}</span></div></div>
    <div id="preBox"></div>
    <div class="group-label">저장할 곳</div>
    <div class="seg exp-seg">${LOCAL.room && !isFull() ? `<button data-m="room" class="${room ? "on" : ""}">방송실로 보내기</button>` : ""}<button data-m="direct" class="${direct ? "on" : ""}" ${pp.found ? "" : "disabled"}>이 컴퓨터 ProPresenter</button><button data-m="bundle" class="${bundle ? "on" : ""}">번들 파일</button><button data-m="folder" class="${expMode === "folder" ? "on" : ""}">복사용 폴더</button><button data-m="ppt" class="${ppt ? "on" : ""}">파워포인트</button></div>
    ${room ? `<div id="roomBox"><div class="note">보낼 것을 살펴보고 있어요…</div></div>` : direct ? `
    <div class="group" style="margin-top:12px">
      <div class="row"><span>ProPresenter 폴더</span><span class="path" title="${esc(pp.folder)}">${esc(pp.folder)} <em class="found">${esc(pp.how)}</em></span></div>
      <div class="row"><span>라이브러리</span>
        ${expNewLib ? `<input id="expLibNew" value="" placeholder="새 라이브러리 이름" style="max-width:260px">`
          : `<select id="expLib">${libOpts.map((n) => `<option ${n === expLib ? "selected" : ""}>${esc(n)}</option>`).join("")}<option value="__new">+ 새 라이브러리…</option></select>`}</div>
      <div class="row"><span>재생목록 「${esc(S.playlist_folder)} / ${esc(svcKey())}」에도 넣기</span>
        <span class="switch"><input type="checkbox" id="expPl" ${pp.running ? "disabled" : "checked"}></span></div>
    </div>
    <div class="note" style="${pp.running ? "" : "background:color-mix(in srgb,#34c759 12%,var(--panel))"}">${pp.running
      ? "ProPresenter가 켜져 있어요. 라이브러리에는 지금 저장돼요. 재생목록은 ProPresenter가 덮어쓸 수 있어 끈 뒤에만 넣어요."
      : "ProPresenter가 꺼져 있어요. 라이브러리와 재생목록에 함께 넣어요."} 같은 이름이 있으면 먼저 물어보고, 이전 파일은 지우지 않고 「_보관」으로 옮겨요.</div>`
    : ppt ? `<div class="group" style="margin-top:12px">
      <div class="row"><span>글자</span>${seg("pptText", pptOpt.text, [["text", "고칠 수 있게"], ["image", "그림으로"]])}</div>
      ${isFull() ? "" : `<div class="row"><span>자막바 뒤 바탕</span>${seg("pptBack", pptOpt.back, [["black", "검정"], ["green", "초록"], ["white", "흰색"]])}</div>`}
      <div class="row"><span>${isFull() ? "항목 끝마다 검은 장 넣기" : "항목 끝마다 빈 장 넣기"}</span><span class="switch"><input type="checkbox" id="pptBlank" ${pptOpt.blank ? "checked" : ""}></span></div></div>
      <div class="note">${pptOpt.text === "text" ? `여는 컴퓨터에도 「${esc(FONTS.find((f) => f.key === S.font)?.name || "같은 글꼴")}」 글꼴이 있어야 모양이 같아요. 없는 곳에서 쓸 거면 「그림으로」를 고르세요.` : "글꼴이 없는 컴퓨터에서도 똑같이 보여요. 대신 글자는 고칠 수 없어요."} 파워포인트는 투명하게 내보내지 못해서 자막바만 있는 장에는 고른 바탕이 깔려요. 배경 영상은 장이 바뀔 때마다 처음부터 나와요.</div>`
    : bundle ? `<div class="note">항목마다 <b>.probundle</b> 파일 하나를 만들어요(자막바 그림 포함). 방송 PC로 옮겨 <b>더블클릭</b>하거나 ProPresenter 「파일 → 가져오기」로 열면 들어가요. 폴더 위치나 방송 PC 경로를 맞출 필요가 없어요. 들어갈 라이브러리는 가져올 때 ProPresenter에서 고릅니다.</div>`
    : `<div class="note">복사용 폴더를 만들어요. 그 안의 ProPresenter 폴더를 방송 PC의 ProPresenter 폴더에 그대로 복사하면 라이브러리 「${esc(expLib)}」에 들어가요. 방송 PC 재생목록은 건드리지 않아요.</div>`}
    <details class="pre" id="expNames"><summary>만들어질 이름 보기</summary><ul class="list"></ul></details>`;
  $("#exportFoot").innerHTML = `<button class="btn primary big" id="expGo" ${room ? "disabled" : ""}>${room ? "방송실로 보내기" : direct ? `라이브러리 「${esc(expLib)}」에 저장` : ppt ? "파워포인트 파일 만들기" : bundle ? "번들 파일 만들기" : "복사용 폴더 만들기"}</button>`;
  $("#expNames ul").innerHTML = expNames.map((n) => `<li>${esc(n)}</li>`).join("");
  if (kept) $("#preBox").replaceWith(kept); else runPreflight($("#preBox"));
  $$("[data-opt=pptText] button, [data-opt=pptBack] button", body).forEach((b) => (b.onclick = () => { pptOpt[b.parentElement.dataset.opt === "pptText" ? "text" : "back"] = b.dataset.v; renderExport(items, total); }));
  if ($("#pptBlank")) $("#pptBlank").onchange = (e) => (pptOpt.blank = e.target.checked);
  $$(".exp-seg button").forEach((b) => (b.onclick = () => { expMode = b.dataset.m; renderExport(items, total); }));
  if ($("#expLib")) $("#expLib").onchange = (e) => { if (e.target.value === "__new") expNewLib = true; else expLib = e.target.value; renderExport(items, total); if (expNewLib) $("#expLibNew").focus(); };
  if ($("#expLibNew")) $("#expLibNew").onchange = (e) => { const v = e.target.value.trim(); if (v) { expLib = v; expNewLib = false; renderExport(items, total); } };
  $("#expGo").onclick = () => (room ? LOCAL.room.send() : doExport(false));
  if (room) LOCAL.room.plan();
  $("#expNames").insertAdjacentHTML("afterend", `<div class="fill-more"><button class="link" data-over="">전체 미리보기 그림 만들기</button><button class="link" data-over="pdf">출력용 PDF 만들기</button></div>`);
  $$("[data-over]", body).forEach((b) => (b.onclick = async () => { const old = b.textContent; b.disabled = true; b.textContent = "만드는 중이에요…"; const r = await api("/api/overview", { method: "POST", body: { service: svc, pdf: !!b.dataset.over } }); b.disabled = false; b.textContent = old;
    if (!r.ok) { toast("만들지 못했어요"); return; } toast(`${r.data.files.length > 1 ? `그림 ${r.data.files.length}장을` : "파일을"} 만들었어요`, { label: "폴더 열기", go: () => api("/api/reveal", { method: "POST", body: { path: r.data.folder } }) }); }));
}
async function doExport(overwrite) {
  const body = $("#exportBody"), go = $("#expGo"); if (go) { go.disabled = true; go.textContent = "만드는 중이에요…"; }
  const playlist = expMode === "direct" && !!$("#expPl")?.checked;
  const r = await api("/api/export", { method: "POST", body: { service: svc, overwrite, playlist, mode: expMode, ppt: pptOpt, library: expLib, pp_folder: expMode === "direct" ? expPP.folder : undefined } });
  if (r.status === 409) {
    body.innerHTML = `<div class="group-label">「${esc(expLib)}」에 같은 이름의 항목이 이미 있어요</div>
      <div class="group"><ul class="list">${r.data.conflict.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></div>
      <div class="note">새로 저장하면 이전 파일은 지우지 않고 「_보관」 폴더로 옮겨요.</div>`;
    $("#exportFoot").innerHTML = `<button class="btn primary big" id="expOver">이전 것은 보관하고 새로 저장</button>`;
    $("#expOver").onclick = () => doExportKeep(playlist);
    return;
  }
  showExportDone(r);
}
async function doExportKeep(playlist) {
  const r = await api("/api/export", { method: "POST", body: { service: svc, overwrite: true, playlist, mode: expMode, library: expLib, pp_folder: expMode === "direct" ? expPP.folder : undefined } });
  showExportDone(r);
}
function showExportDone(r) {
  const body = $("#exportBody"); $("#exportFoot").innerHTML = "";
  if (!r.ok) { body.innerHTML = `<div class="note">${esc(r.data?.error || `보내지 못했어요. (${r.status})`)}</div>`; return; }
  const d = r.data, direct = expMode === "direct";
  body.innerHTML = `<div class="center"><div class="done-mark"><svg viewBox="0 0 24 24"><path d="m5 12.5 4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
      <h3 style="margin:0 0 4px">${direct ? `라이브러리 「${esc(d.library_name)}」에 저장했어요` : d.ppt ? "파워포인트 파일을 만들었어요" : d.bundle ? "번들 파일을 만들었어요" : "복사용 폴더를 만들었어요"}</h3>
      <div style="color:var(--text-2)">항목 ${d.items.length}개 · 슬라이드 ${d.slides}장${d.playlist ? " · 재생목록에도 넣음" : ""}</div></div>
    ${d.playlist_skip ? `<div class="note">${esc(d.playlist_skip)}</div>` : ""}
    ${d.checked ? `<div class="note" style="${d.missing?.length ? "" : "background:color-mix(in srgb,#30a46c 12%,var(--panel))"}">${esc(d.checked)}${(d.missing || []).map((m) => `<br>· ${esc(m.item)}: ${m.files.map(esc).join(", ")}`).join("")}</div>` : ""}
    ${(d.notes || []).map((n) => `<div class="note">${esc(n)}</div>`).join("")}
    ${d.bundle ? `<div class="note">방송 PC로 옮겨 순서대로 더블클릭(또는 ProPresenter 「파일 → 가져오기」)하세요. 재생목록은 가져온 뒤 ProPresenter에서 만들어요.</div>` : ""}
    ${direct ? `<div class="note" style="background:color-mix(in srgb,#0a84ff 10%,var(--panel))">ProPresenter 왼쪽 라이브러리 「${esc(d.library_name)}」에서 확인하세요. 바로 안 보이면 ProPresenter를 껐다 켜 주세요.</div>` : ""}
    <div class="group-label">저장한 곳</div><div class="group"><div class="row"><span class="path">${esc(d.library)}</span></div></div>
    ${d.backup ? `<div class="group-label">이전 파일 보관</div><div class="group"><div class="row"><span class="path">${esc(d.backup)}</span></div></div>` : ""}
    <button class="btn wide" id="expReveal">폴더 열기</button>
    ${d.ppt ? "" : pcCheckBox(d.items)}`;
  wirePcCheck(d.items);
  $("#expReveal").onclick = () => api("/api/reveal", { method: "POST", body: { path: direct ? d.library : d.folder } });
}

/* ---------- AI로 순서 만들기 (예배 순서 위 카드 하나) ---------- */
const ACCEPT = ".jpg,.jpeg,.png,.webp,.gif,.pdf,.hwpx,.docx,.txt,.md,.mp4,.mov,.m4v,.mkv,.webm";
let impFiles = [], impNote = "", impLink = "", impResult = null, aiState = null, PROVIDERS = {}, loginTimer = null;
const fileKind = (n) => /\.(hwpx|docx|txt|md)$/i.test(n) ? "원고" : /\.pdf$/i.test(n) ? "PDF" : /\.(mp4|mov|m4v|mkv|webm)$/i.test(n) ? "영상" : "그림";
const prov = () => ({ antigravity: "agy" }[S.ai_provider] || S.ai_provider || "claude");
async function refreshAI() {
  const r = await api(`/api/ai/status?provider=${prov()}`);
  aiState = r.data?.status || {}; PROVIDERS = r.data?.providers || PROVIDERS;
  $("#aiProv").innerHTML = Object.entries(PROVIDERS).map(([k, v]) =>
    `<option value="${k}" ${k === prov() ? "selected" : ""}>${esc(v.name)}${r.data?.found?.[k] === false ? " (설치 안 됨)" : ""}</option>`).join("");
  renderLogin();
}
async function setProv(k) {
  await api("/api/settings", { method: "PUT", body: { ai_provider: k } }); S.ai_provider = k;
  aiState = null; renderLogin(); await refreshAI();
}
function renderLogin() {
  const st = aiState, p = PROVIDERS[prov()] || {}, row = $("#loginRow");
  $("#aiPill .dot").className = `dot ${st ? (st.logged_in ? "ok" : "bad") : ""}`;
  $("#aiPill").title = !st ? "연결 확인 중" : st.logged_in ? `${st.name} 연결됨${st.plan ? " · " + st.plan : ""}` : "로그인이 필요해요";
  const ok = $("#aiOk"); ok.hidden = !(st && st.logged_in);
  if (st?.logged_in) ok.querySelector("span").textContent = `${st.name} 연결됨${st.plan ? " · " + st.plan : ""} — 「다음」을 눌러 주세요`;
  if (!st || st.logged_in) { row.hidden = true; row.innerHTML = ""; if ($("#wizard") && !$("#wizard").hidden) goStep(wizStep); return; }
  row.hidden = false;
  row.innerHTML = !st.found
    ? `<b>${esc(st.name)}</b> 프로그램이 이 컴퓨터에 없어요. <a href="${esc(p.site)}" target="_blank">설치하기</a> 뒤 새로고침해 주세요. (필요한 것: ${esc(p.plan)})`
    : `<b>${esc(st.name)}</b>에 본인 계정으로 로그인해 주세요 (${esc(p.plan)}). 브라우저에 그 회사의 로그인 창이 열리고, 마치면 저절로 연결돼요.<br>
       <span class="login-ways">${(p.ways || [["", "로그인"]]).map(([w, l], i) => `<button class="btn ${i ? "" : "primary"}" data-way="${w}">${esc(l)}</button>`).join("")}</span><div id="loginLive"></div>`;
  $$("[data-way]", row).forEach((b) => (b.onclick = () => startLogin(b)));
}
function syncMini() {
  $("#miniChips").innerHTML = impFiles.map((f, i) => `<span class="chip"><span>${fileKind(f.name)} · ${esc(f.name)}</span><button data-mrm="${i}" title="빼기">×</button></span>`).join("");
  $$("[data-mrm]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); impFiles.splice(+b.dataset.mrm, 1); syncMini(); }));
  $("#refLink").value = impLink; $("#impNote").value = impNote;
}
const fullNote = () => impNote.trim();

/* ③ 디자인 고르기 — 순서가 생긴 뒤: 이번 예배 가사로 자막바 모양을 보며 고르고, 대표 색도 여기서 */
function renderDesign() {
  const box = $("#designBox"); if (!box || !svc) return;
  if (!svc.items.length) { box.innerHTML = `<div class="step"><i>3</i><span>디자인 고르기</span></div><small class="starter-hint">순서를 만들면 이번 예배 가사로 자막 모양을 보며 고를 수 있어요.</small>`; return; }
  const txt = sampleText();
  if (isFull() && JSON.stringify([S.accent, S.font, S.logo, { ...(svc.screen_opt || {}), design: undefined }, txt]) !== fullSampleKey) loadFullSamples(svc.screen_opt || {}).then(() => { renderDesign(); fillSettings(); });
  box.innerHTML = `<div class="step"><i>3</i><span>디자인 고르기 <em>모든 항목의 기본 모양</em></span></div>
    <p class="pane-lead">이번 예배 자막 모양을 고르세요. 모든 항목의 기본 모양이 되고, 항목마다 따로 바꿀 수도 있어요.</p>
    <div class="design-grid">${Object.entries(CHURCH.sets).map(([k, c]) => `<button class="dcard church ${"church:" + k === S.bar_style ? "on" : ""}" data-bar="church:${k}">
      <div class="frame bg-camera">${slideHTML((isFull() && fullSample?.["church:" + k]) || churchSample(k, txt))}</div><span>우리 교회 · ${esc(c.name)} <em>${esc(c.sub)}</em></span></button>`).join("")}${Object.entries(BARSTYLES).map(([k, name]) => `<button class="dcard ${k === S.bar_style ? "on" : ""}" data-bar="${k}">
      <div class="frame bg-camera">${slideHTML((isFull() && fullSample?.[k]) || sampleSlide(k, txt))}</div><span>${esc(name)}</span></button>`).join("")}</div>
    ${slotPanel()}
    <div class="swatch-row"><small>대표 색</small>${SWATCHES.map((c) => `<button class="sw ${c === S.accent.toLowerCase() ? "on" : ""}" style="background:${c};color:${c}" data-acc="${c}" title="${c}"></button>`).join("")}</div>`;
  $$("[data-bar]", box).forEach((b) => (b.onclick = () => pickStyle(b.dataset.bar)));
  wireSlots(box);
  $$("[data-acc]", box).forEach((b) => (b.onclick = () => saveSettings({ accent: b.dataset.acc })));
}

/* ④ 순서 채우기 — 순서가 생긴 뒤에만: 순서 자막 이름 칸, 가사 없는 곡은 「악보 넣기」, 본문 없는 성경은 「본문 넣기」 */
function renderFill() {
  const box = $("#fillBox"); if (!box || !svc) return;
  const labels = svc.items.filter((x) => x.kind === "label" && x.enabled !== false);
  const songs = svc.items.filter((x) => x.kind === "lyrics" && x.enabled !== false && !(x.text || "").trim());
  const verses = svc.items.filter((x) => x.kind === "bible" && x.enabled !== false && !(x.text || "").trim());
  if (!svc.items.length) { box.innerHTML = `<div class="step"><i>4</i><span>순서 채우기</span></div><small class="starter-hint">2번으로 순서를 만들면 여기에 순서 자막 이름 칸, 가사·본문 넣을 곳이 나와요.</small>`; return; }
  box.innerHTML = `<div class="step"><i>4</i><span>순서 채우기 <em>${labels.length + songs.length + verses.length ? "빈칸을 채워 주세요" : ""}</em></span></div>
    <p class="pane-lead">순서 자막에 나갈 이름을 적고, 가사·본문이 빈 곳을 채우세요. 적는 대로 바로 자막에 들어가요.</p>
    <div class="fill">
    ${labels.map((x) => `<label class="fill-row"><i class="kind label k"></i><span title="${esc(x.label)}">${esc(x.label || "순서")}</span>
      <input data-fill="${x.id}" value="${esc(x.text)}" placeholder="맡은 분 (예: 홍길동 장로)"></label>`).join("")}
    ${songs.length ? `<div class="bulk-tabs"><button data-bt="sheet" class="${bulkTab === "sheet" ? "on" : ""}">악보로 넣기</button><button data-bt="text" class="${bulkTab === "text" ? "on" : ""}">가사 붙여넣기</button><span>가사가 필요한 ${songs.length}곡을 한꺼번에</span></div>
      ${bulkTab === "sheet" ? `<div class="bulk-drop" id="bulkDrop"><b>찬양 악보 한꺼번에 넣기</b><small>악보를 모두 끌어다 놓거나 눌러서 고르세요. 곡 이름에 맞춰 알아서 채워요.</small></div>
      <input type="file" id="bulkFile" multiple accept=".jpg,.jpeg,.png,.webp,.pdf" hidden>`
      : `<textarea class="memo bulk-text" id="bulkText" placeholder="곡 제목을 한 줄 쓰고 그 아래 가사를 붙여넣으세요. 여러 곡을 이어서 붙여도 돼요.&#10;&#10;나의 마음을&#10;나의 마음을 정금과 같이 정결케 하소서…&#10;&#10;시선&#10;내게로부터 눈을 들어…">${esc(bulkPaste)}</textarea>
      <button class="btn primary" id="bulkGo" style="margin-top:8px">가사 채우기</button>`}` : ""}
    ${bulkLeft.length ? `<div class="bulk-left">순서에 맞는 곡을 못 찾은 악보: ${bulkLeft.map((x) => `<b>${esc(x.title)}</b>`).join(", ")}
      <button id="bulkAdd">순서에 새로 넣기</button></div>` : ""}
    ${songs.map((x) => `<div class="fill-row song"><i class="kind lyrics k"></i><span title="${esc(x.title)}">${esc(x.title || "찬양")}</span>
      <span class="row-btns"><button data-paste="${x.id}">가사 붙여넣기</button><button data-sheet="${x.id}">악보 넣기</button></span></div>`).join("")}
    ${verses.map((x) => `<div class="fill-row song"><i class="kind bible k"></i><span title="${esc(x.ref)}">${esc(x.ref || "성경")}</span>
      <button data-verse="${x.id}">본문 넣기</button></div>`).join("")}
    ${!(labels.length + songs.length + verses.length) ? "" : ""}
    ${!songs.length && !verses.length ? `<div class="fill-done">가사·본문이 다 채워졌어요</div>` : ""}
    </div><input type="file" id="sheetFile" multiple accept=".jpg,.jpeg,.png,.webp,.pdf" hidden>`;
  $$("[data-fill]", box).forEach((el) => (el.oninput = () => {
    const it = svc.items.find((y) => y.id === el.dataset.fill); if (!it) return;
    it.text = el.value; $(`.item[data-id="${it.id}"] .t`).textContent = itemTitle(it);
    delete slidesCache[it.id]; if (it.id === selId) { const i = $("#editor [data-f=text]"); if (i) i.value = el.value; schedulePreview(); }
    persist();
  }));
  $$("[data-verse]", box).forEach((b) => (b.onclick = async () => { await select(b.dataset.verse); $("#editor textarea")?.focus(); }));
  $$("[data-sheet]", box).forEach((b) => (b.onclick = () => { const f = $("#sheetFile"); f.dataset.for = b.dataset.sheet; f.click(); }));
  $("#sheetFile").onchange = (e) => fillSong(e.target.dataset.for, [...e.target.files]);
  $$("[data-paste]", box).forEach((b) => (b.onclick = async () => { await select(b.dataset.paste); $("#editor textarea")?.focus(); toast("가운데 가사 칸에 붙여넣어 주세요"); }));
  $$("[data-bt]", box).forEach((b) => (b.onclick = () => { bulkTab = b.dataset.bt; renderFill(); }));
  if ($("#bulkText")) $("#bulkText").oninput = (e) => (bulkPaste = e.target.value);
  if ($("#bulkGo")) $("#bulkGo").onclick = () => {
    if (!bulkPaste.trim()) { toast("가사를 붙여넣어 주세요"); return; }
    fillSongsBulk([new File([bulkPaste], "붙여넣은 가사.txt", { type: "text/plain" })], true);
  };
  const bd = $("#bulkDrop", box);
  if (bd) {
    bd.onclick = () => $("#bulkFile").click();
    $("#bulkFile").onchange = (e) => fillSongsBulk([...e.target.files]);
    bd.ondragover = (e) => { e.preventDefault(); bd.classList.add("over"); };
    bd.ondragleave = () => bd.classList.remove("over");
    bd.ondrop = (e) => { e.preventDefault(); e.stopPropagation(); bd.classList.remove("over"); fillSongsBulk([...e.dataTransfer.files]); };
  }
  if ($("#bulkAdd")) $("#bulkAdd").onclick = () => {
    let at = Math.max(-1, ...svc.items.map((x, i) => (x.kind === "lyrics" ? i : -1))) + 1;
    bulkLeft.forEach((x) => svc.items.splice(at++, 0, { ...x, id: uid(), enabled: true }));
    toast(`${bulkLeft.length}곡을 마지막 찬양 뒤에 넣었어요`); bulkLeft = []; persist(); renderItems();
  };
}
// 찬양 악보 여러 장 → AI 한 번 → 곡 이름이 맞는 빈 찬양 칸에 채움
let bulkLeft = [], bulkTab = "sheet", bulkPaste = "";
const sameSong = (a, b) => { const x = normT(a), y = normT(b); if (!x || !y) return false;
  if (x.includes(y) || y.includes(x)) return true;
  const n = (t) => (t.match(/(\d{1,3})\s*장/) || [])[1]; return !!n(a) && n(a) === n(b); };
async function fillSongsBulk(files, pasted = false) {
  files = files.filter((f) => /\.(jpe?g|png|webp|pdf|txt)$/i.test(f.name));
  if (!files.length) { toast("악보 그림이나 PDF를 넣어 주세요"); return; }
  if (!aiState?.logged_in) { goStep(1); toast("먼저 1번에서 로그인해 주세요"); return; }
  const holes = svc.items.filter((x) => x.kind === "lyrics" && x.enabled !== false && !(x.text || "").trim());
  const bd = $("#bulkDrop") || $("#bulkGo"), t0 = Date.now();
  const what = pasted ? "붙여넣은 가사를 곡마다 나누는" : `악보 ${files.length}장을 읽는`;
  const tick = setInterval(() => { if (!bd) return; if (pasted) { bd.disabled = true; bd.textContent = `${what} 중이에요 · ${Math.round((Date.now() - t0) / 1000)}초`; }
    else bd.innerHTML = `<div class="spinner" style="width:22px;height:22px;margin:0 auto 6px;border-width:3px"></div><b>${what} 중이에요 · ${Math.round((Date.now() - t0) / 1000)}초</b><small>보통 1~2분 걸려요</small>`; }, 500);
  if (bd && !pasted) bd.style.pointerEvents = "none";
  const fd = new FormData(); files.forEach((f) => fd.append("files", f, f.name));
  fd.append("note", (pasted ? "붙여넣은 가사.txt는 사용자가 붙여넣은 찬양 가사 모음이에요(악보 대신). 곡 제목 줄을 기준으로 곡마다 나누고, 가사는 글자 그대로(낱말을 바꾸거나 채우지 말 것) 한 줄 12~22자쯤 화면 줄로 나눠 sections에 넣어 주세요. 진행 표시가 없으면 적힌 순서대로.\n" : "") + `이 자료의 찬양 가사와 진행만 옮겨 주세요. 예배 순서는 만들지 말고 items에는 곡마다 lyrics 하나씩만 넣어 주세요.\n이번 예배에서 가사가 필요한 곡: ${holes.map((x) => x.title).join(", ")}\n악보 곡 제목이 이 이름들과 같은 곡이면 title을 이 이름 그대로 써 주세요.`);
  fd.append("provider", prov());
  let r;
  try { const res = await fetch("/api/ai/build", { method: "POST", body: fd }); r = { ok: res.ok, data: await res.json().catch(() => null) }; }
  catch (e) { r = { ok: false, data: { error: "서버에 연결하지 못했어요." } }; }
  clearInterval(tick);
  if (!r.ok) { toast(r.data?.error || "가사를 읽지 못했어요"); renderFill(); return; }
  if (pasted) bulkPaste = "";
  const got = (r.data.items || []).filter((x) => x.kind === "lyrics" && (x.text || "").trim());
  let filled = 0, warn = 0; bulkLeft = [];
  for (const g of got) {
    const hole = holes.find((h) => !(h.text || "").trim() && sameSong(h.title, g.title));
    if (hole) { hole.text = g.text; hole.ai = g.ai; delete slidesCache[hole.id]; filled++; warn += g.ai?.uncertain?.length || 0; }
    else bulkLeft.push({ kind: "lyrics", title: g.title, text: g.text, ai: g.ai });
  }
  persist(); renderItems();
  toast(`${filled}곡 가사를 채웠어요${warn ? ` · 확인할 줄 ${warn}개` : ""}${bulkLeft.length ? ` · 못 맞춘 악보 ${bulkLeft.length}곡` : ""}`);
}
async function fillSong(id, files) {
  const it = svc.items.find((y) => y.id === id); if (!it || !files.length) return;
  if (!aiState?.logged_in) { goStep(1); toast("먼저 1번에서 로그인해 주세요"); return; }
  const btn = $(`[data-sheet="${id}"]`); if (btn) { btn.disabled = true; btn.textContent = "읽는 중…"; }
  const fd = new FormData(); files.forEach((f) => fd.append("files", f, f.name));
  fd.append("note", `이 악보는 「${it.title}」 한 곡이에요. 이 곡의 가사와 진행만 옮겨 주세요. 다른 순서는 만들지 마세요.`);
  fd.append("provider", prov());
  let r;
  try { const res = await fetch("/api/ai/build", { method: "POST", body: fd }); r = { ok: res.ok, data: await res.json().catch(() => null) }; }
  catch (e) { r = { ok: false, data: { error: "서버에 연결하지 못했어요." } }; }
  const got = r.ok && (r.data.items || []).find((x) => x.kind === "lyrics" && (x.text || "").trim());
  if (!got) { toast(r.data?.error || "악보에서 가사를 읽지 못했어요"); renderFill(); return; }
  it.text = got.text; it.ai = got.ai; delete slidesCache[it.id];
  persist(); await select(it.id);
  toast(got.ai?.uncertain?.length ? `가사를 넣었어요 · 확인할 줄 ${got.ai.uncertain.length}개` : "가사를 넣었어요");
}
/* 팝업: 한 단계씩 */
let wizStep = 1;
function openWizard(step) {
  $("#sheetBackdrop").hidden = false; $("#wizard").hidden = false;
  goStep(step || (aiState && !aiState.logged_in ? 1 : 2));
}
function goStep(n) {
  if (n >= 3 && !svc.items.length) n = 2;
  wizStep = n;
  $$("#wizard .pane").forEach((p) => p.classList.toggle("on", +p.dataset.step === n));
  $$("#wizSteps button").forEach((b) => { const k = +b.dataset.go;
    b.classList.toggle("cur", k === n); b.classList.toggle("done", k < n || (k === 1 && aiState?.logged_in && n !== 1));
    b.disabled = k >= 3 && !svc.items.length; });
  if (n === 3) renderDesign();
  if (n === 4) renderFill();
  updateFoot();
}
function updateFoot() {
  const prev = $("#wizPrev"), next = $("#wizNext"), skip = $("#wizSkip"), busy = $("#importBody").dataset.busy === "1";
  const showingResult = wizStep === 2 && !!impResult;
  prev.style.visibility = wizStep === 1 ? "hidden" : "visible";
  next.hidden = showingResult; next.disabled = busy; prev.disabled = busy;
  next.className = "btn primary";
  skip.textContent = "";
  if (wizStep === 1) next.textContent = "다음";
  if (wizStep === 2) { next.textContent = "순서 만들기"; next.className = "btn magic";
    if (svc.items.length && !showingResult && !busy) skip.textContent = "지금 순서로 계속 →"; }
  if (wizStep === 3) next.textContent = "다음";
  if (wizStep === 4) next.textContent = "끝내기";
}
function addFiles(list) {
  const ok = [...list].filter((f) => ACCEPT.split(",").some((x) => f.name.toLowerCase().endsWith(x)));
  if (ok.length < list.length) toast("그림·PDF·hwpx·docx·txt·영상만 넣을 수 있어요");
  impFiles.push(...ok); impResult = null; syncMini(); starterErr("");
  if ($("#wizard").hidden) openWizard(2); else if (wizStep !== 2) goStep(2);
}
function starterErr(msg) {
  $("#starterErr")?.remove();
  if (msg) $("#makeForm").insertAdjacentHTML("afterbegin", `<div class="starter-err" id="starterErr" style="margin:0 0 12px">${esc(msg)}</div>`);
}
async function startLogin(btn) {
  const r = await api("/api/ai/login", { method: "POST", body: { provider: prov(), way: btn.dataset.way } });
  if (!r.ok) { toast(r.data?.error || "로그인을 시작하지 못했어요"); return; }
  $$("[data-way]").forEach((b) => (b.disabled = true)); btn.textContent = "브라우저에서 로그인을 마쳐 주세요…";
  clearInterval(loginTimer); loginTimer = setInterval(pollLogin, 2000); pollLogin();
}
async function pollLogin() {
  const r = await api(`/api/ai/login?provider=${prov()}`); const d = r.data || {};
  const live = $("#loginLive");
  if (d.running) {
    if (live && !live.dataset.shown && (d.url || d.asks_code)) {
      live.dataset.shown = 1;
      live.innerHTML = `${d.url ? `<a href="${esc(d.url)}" target="_blank">브라우저가 안 열리면 여기를 눌러 주세요</a>` : ""}
        <div class="code"><input id="loginCode" placeholder="코드가 보이면 붙여넣기"><button class="btn primary" id="btnCode" style="margin:0">확인</button></div>`;
      $("#btnCode").onclick = async () => { const c = $("#loginCode").value.trim(); if (!c) return;
        const x = await api("/api/ai/login/code", { method: "POST", body: { code: c } }); toast(x.ok ? "코드를 보냈어요" : x.data?.error); };
    }
    return;
  }
  clearInterval(loginTimer);
  aiState = d.status || null; if (!aiState) await refreshAI(); else renderLogin();
  toast(aiState?.logged_in ? `${aiState.name} 연결됐어요` : "로그인이 끝나지 않았어요. 다시 눌러 주세요.");
}
async function runImport() {
  if (!impLink.trim() && !impFiles.length && !fullNote()) { toast("파일이나 메모를 넣어 주세요"); return; }
  if (impLink.trim() && !/^https?:\/\/(www\.|m\.)?(youtube\.com|youtu\.be)\//.test(impLink.trim())) { starterErr("레퍼런스 영상은 유튜브 링크를 넣어 주세요."); return; }
  if (!aiState) await refreshAI();
  if (!aiState?.logged_in) { goStep(1); toast("먼저 로그인해 주세요"); return; }
  starterErr("");
  const t0 = Date.now(), hasVideo = impLink.trim() || impFiles.some((f) => fileKind(f.name) === "영상");
  const msg = () => `${Math.round((Date.now() - t0) / 1000)}초 · 보통 1~3분${hasVideo ? " (영상은 더 걸려요)" : ""}. 창을 닫지 말아 주세요.`;
  $("#makeForm").hidden = true; $("#importBody").dataset.busy = "1"; updateFoot();
  $("#importBody").innerHTML = `<div class="working"><div class="spinner"></div><b>${esc(PROVIDERS[prov()]?.name || "AI")}가 자료를 읽고 순서를 만드는 중이에요</b><small id="impTime">${msg()}</small></div>`;
  const tick = setInterval(() => { const el = $("#impTime"); if (el) el.textContent = msg(); }, 1000);
  const fd = new FormData();
  impFiles.forEach((f) => fd.append("files", f, f.name));
  fd.append("note", fullNote()); fd.append("link", impLink.trim()); fd.append("provider", prov());
  let r;
  try { const res = await fetch("/api/ai/build", { method: "POST", body: fd }); r = { ok: res.ok, data: await res.json().catch(() => null) }; }
  catch (e) { r = { ok: false, data: { error: "서버에 연결하지 못했어요." } }; }
  clearInterval(tick); $("#importBody").dataset.busy = "";
  if (!r.ok) {
    $("#importBody").innerHTML = ""; $("#makeForm").hidden = false; updateFoot();
    if (r.data?.need_login) { aiState = { ...(aiState || {}), logged_in: false, found: true }; renderLogin(); goStep(1); }
    starterErr(r.data?.error || "만들지 못했어요."); return;
  }
  impResult = r.data; impResult.items.forEach((x) => { x.id = uid(); x.enabled = true; });
  renderImportResult();
}
function itemState(x) {
  if (x.kind === "lyrics") {
    if (!(x.text || "").trim()) return `<span class="pill need">가사 필요</span>`;
    const n = x.text.split(/\n\s*\n/).length;
    return (x.ai?.uncertain?.length ? `<span class="pill warn">확인 ${x.ai.uncertain.length}줄</span> ` : "") + `<span class="pill ok">가사 ${n}장</span>`;
  }
  if (x.kind === "bible") return (x.text || "").trim() ? `<span class="pill ok">본문 있음</span>` : `<span class="pill need">본문 붙여넣기</span>`;
  return "";
}
function renderImportResult() {
  const d = impResult; $("#makeForm").hidden = true;
  const need = d.items.filter(needsText).length;
  $("#importBody").innerHTML = `
    <div class="summary"><div><b>${d.items.length}</b><span>항목</span></div><div><b>${d.items.filter((x) => x.kind === "lyrics" && x.text).length}</b><span>가사 채움</span></div><div><b>${need}</b><span>더 넣을 것</span></div></div>
    ${d.checks?.length ? `<div class="note">${d.checks.map(esc).join("<br>")}</div>` : ""}
    <div class="group-label">${esc(d.title || "예배")} ${d.date ? `· ${esc(d.date)}` : ""} <span style="color:var(--text-3)">· ${d.seconds}초 걸림</span></div>
    <div class="group"><ul class="plan">${d.items.map((x) => `<li class="k-${x.kind}"><i class="kind ${x.kind}"></i>
      <div class="t">${esc(itemTitle(x))}${x.kind === "bible" && x.note ? `<small>${esc(x.note)}</small>` : x.kind === "title" && x.sub ? `<small>${esc(x.sub)}</small>` : ""}</div>${itemState(x)}</li>`).join("")}</ul></div>
    <div class="btn-row"><button class="btn primary" id="impNew">새 예배로 만들기</button><button class="btn" id="impAppend" style="background:var(--line-2);color:var(--blue)">지금 순서에 넣기</button></div>
    <button class="btn wide" id="impBack">자료 고치고 다시 만들기</button>`;
  $("#impNew").onclick = () => applyImport(true);
  $("#impAppend").onclick = () => applyImport(false);
  $("#impBack").onclick = () => { impResult = null; $("#importBody").innerHTML = ""; $("#makeForm").hidden = false; updateFoot(); $("#impNote").focus(); };
  updateFoot();
}
const normT = (t) => (t || "").replace(/[\s\W_]+/gu, "").toLowerCase();
function applyImport(fresh) {
  const d = impResult;
  if (!fresh) {
    let at = svc.items.length;
    for (const x of d.items) {
      // 가사만 채우러 넣은 악보: 같은 이름의 빈 가사 항목이 있으면 거기에 채움
      const hole = x.kind === "lyrics" && x.text && svc.items.find((y) => y.kind === "lyrics" && !(y.text || "").trim()
        && normT(y.title) && (normT(y.title).includes(normT(x.title)) || normT(x.title).includes(normT(y.title))));
      if (hole) { hole.text = x.text; hole.ai = x.ai; delete slidesCache[hole.id]; }
      else svc.items.splice(at++, 0, x);
    }
  }
  impFiles = []; impNote = ""; impLink = ""; impResult = null; syncMini();
  $("#importBody").innerHTML = ""; $("#makeForm").hidden = false;
  if (fresh) finishBuild({ title: d.title || "새 예배", date: d.date || nextSunday(), items: d.items }).then((s) => useService(s, null, s.items.find(needsText)?.id));
  else { selId = svc.items.find(needsText)?.id || svc.items[0]?.id; persist(); select(selId); }
  toast(fresh ? "새 예배를 만들었어요 · 이제 디자인을 골라 주세요" : "순서에 넣었어요 · 이제 디자인을 골라 주세요");
  goStep(3);
}

/* ---------- 불러오기 ---------- */
async function openList() {
  const r = await api("/api/services");
  $("#svcList").innerHTML = (r.data || []).map((x) => `<div class="svc-row"><button class="svc-open" data-n="${esc(x.name)}"><span>${esc(x.name)}</span><small>${x.updated}</small></button><button class="btn tool" data-ver="${esc(x.name)}" title="고치기 전 모습으로 돌아가기">저장본</button></div><div class="ver-list" hidden></div>`).join("")
    || `<div class="row"><span>아직 저장한 예배가 없어요</span></div>`;
  $$("[data-n]").forEach((b) => (b.onclick = async () => { closeSheets(); await loadService(b.dataset.n); }));
  $$("[data-ver]").forEach((b) => (b.onclick = async () => {
    const box = b.closest(".svc-row").nextElementSibling; if (!box.hidden) { box.hidden = true; return; }
    const name = b.dataset.ver, vs = (await api(`/api/services/${encodeURIComponent(name)}/versions`)).data || [];
    box.hidden = false;
    box.innerHTML = vs.length ? vs.map((v) => `<button data-v="${v.id}">${esc(v.when)} <small>항목 ${v.items}개</small></button>`).join("") : `<small class="hint">아직 저장본이 없어요. 고치기 시작하면 5분에 한 번씩 남겨요.</small>`;
    $$("[data-v]", box).forEach((x) => (x.onclick = async () => {
      const old = await api(`/api/services/${encodeURIComponent(name)}/versions/${x.dataset.v}`); if (!old.ok) { toast("저장본을 열지 못했어요"); return; }
      closeSheets(); if (savedKey !== name) await loadService(name);
      svc = old.data; slidesCache = {}; $("#svcTitle").value = svc.title || ""; $("#svcDate").value = svc.date || "";
      persist(); await select(svc.items[0]?.id || null); toastUndo("저장본으로 돌아왔어요"); }));
  }));
  openSheet("#openSheet");
}
async function loadService(name) {
  const r = await api(`/api/services/${encodeURIComponent(name)}`);
  if (!r.ok) return false;
  await useService(r.data, name);
  try { localStorage.setItem("cs.last", name); } catch (e) {}
  return true;
}

/* ---------- 시작 ---------- */
async function init() {
  const r = await api("/api/settings");
  S = r.data.settings; FONTS = r.data.fonts; BARSTYLES = r.data.bar_styles; CHURCH = r.data.church || CHURCH;
  [BGS, SOUNDS] = await Promise.all([api("/api/backgrounds"), api("/api/sounds")]).then((x) => x.map((y) => y.data || []));
  let last = null; try { last = localStorage.getItem("cs.last"); } catch (e) {}
  if ((await api("/api/local")).ok || !(last && (await loadService(last)))) {   // 예배 카드가 있으면 늘 첫 화면부터
    await useService(blankService());
  }
  fillSettings(); bindSettings();
  $("#svcTitle").onchange = (e) => { svc.title = e.target.value.trim(); persist(); };   // 다 쓴 뒤 한 번만(쓰는 중간 이름으로 저장본이 생기지 않게)
  $("#svcDate").onchange = (e) => { svc.date = e.target.value; persist(); };
  $("#btnUndo").onclick = $("#rvUndo").onclick = undo; $("#btnRedo").onclick = redo;
  $("#btnStart").onclick = openStart;
  $("#btnMore").onclick = (e) => { e.stopPropagation(); const m = $("#moreMenu"); m.hidden = !m.hidden; $("#btnMore").setAttribute("aria-expanded", String(!m.hidden)); };
  $$("#setTabs button").forEach((b) => (b.onclick = () => setTab(b.dataset.tab)));
  $("#btnAdd").onclick = (e) => { e.stopPropagation(); $("#addMenu").hidden = !$("#addMenu").hidden; };
  document.addEventListener("click", () => { $("#addMenu").hidden = $("#moreMenu").hidden = true; $("#btnMore").setAttribute("aria-expanded", "false"); });
  $$("#addMenu button[data-kind]").forEach((b) => (b.onclick = () => {
    const it = { id: uid(), kind: b.dataset.kind, enabled: true, text: "" };
    if (it.kind === "page") it.title = "교회 소식";
    if (it.kind === "prayer") it.title = "연약한 지체를 위한 기도";
    const near = svc.items.find((x) => isChurch(x.bar)); if (near && !["picture", "video"].includes(it.kind)) it.bar = near.bar;   // 이 예배가 쓰는 교회 디자인을 따라감
    svc.items.splice(addAt(), 0, it); select(it.id); persist();
    setTimeout(() => $("#editor input, #editor textarea")?.focus(), 50);
  }));
  $$("#backdrop button").forEach((b) => (b.onclick = () => { bg = b.dataset.bg; $$("#backdrop button").forEach((x) => x.classList.toggle("on", x === b)); renderPreview(); }));
  $("#btnSettings").onclick = () => openSheet("#settingsSheet");
  $("#btnExport").onclick = () => exportFlow();
  if ($("#btnPrint")) $("#btnPrint").onclick = () => printOverview();
  $("#btnOpen").onclick = openList; $("#btnScreen").onclick = openScreen;
  // 예배 순서 위 「AI로 순서 만들기」 카드
  refreshAI();
  $("#btnAI").onclick = () => openWizard();
  $$("#wizSteps button").forEach((b) => (b.onclick = () => goStep(+b.dataset.go)));
  $("#wizPrev").onclick = () => goStep(Math.max(1, wizStep - 1));
  $("#wizSkip").onclick = () => goStep(3);
  $("#wizNext").onclick = () => {
    if (wizStep === 1) goStep(2);
    else if (wizStep === 2) runImport();
    else if (wizStep === 3) goStep(4);
    else { closeSheets(); toast("다 됐어요. 「검토」로 한 번 넘겨 보고 저장하세요"); }
  };
  $("#refLink").oninput = (e) => { impLink = e.target.value; impResult = null; };
  $("#impNote").oninput = (e) => { impNote = e.target.value; impResult = null; };
  $("#aiProv").onchange = (e) => setProv(e.target.value);
  const md = $("#miniDrop"), mf = $("#miniFile");
  mf.accept = ACCEPT; md.onclick = () => mf.click(); mf.onchange = () => { addFiles(mf.files); mf.value = ""; };
  md.ondragover = (e) => { e.preventDefault(); md.classList.add("over"); };
  md.ondragleave = () => md.classList.remove("over");
  md.ondrop = (e) => { e.preventDefault(); e.stopPropagation(); md.classList.remove("over"); addFiles(e.dataTransfer.files); };
  // 창 어디에나 파일을 끌어다 놓으면 카드로
  document.addEventListener("dragover", (e) => { if (e.dataTransfer?.types?.includes("Files")) e.preventDefault(); });
  document.addEventListener("drop", (e) => { if (e.dataTransfer?.files?.length) { e.preventDefault(); addFiles(e.dataTransfer.files); } });
  $("#sheetBackdrop").onclick = closeSheets;
  $$("[data-close]").forEach((b) => (b.onclick = closeSheets));
  document.addEventListener("keydown", (e) => {
    const typing = ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName) && document.activeElement.type !== "checkbox";
    if ((e.metaKey || e.ctrlKey) && !typing && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? redo() : undo(); return; }   // 글 칸 안에서는 그 칸의 되돌리기
    if (!$("#review").hidden) return;  // 검토 화면은 review.js가 받음
    if (e.key === "Escape") { closeSheets(); $("#addMenu").hidden = $("#moreMenu").hidden = true; }
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    const n = (slidesCache[selId] || []).length;
    if (e.key === "ArrowRight" && slideIdx < n - 1) { slideIdx++; renderPreview(); }
    if (e.key === "ArrowLeft" && slideIdx > 0) { slideIdx--; renderPreview(); }
  });
}
init();

/* ---------- 12/7 우리 교회 자막바 구성(주일 1·2부 세이지 · 3부 테라코타) ---------- */
const isChurch = (v) => (v || "").startsWith("church:");
const churchSet = (v) => (isChurch(v) ? v.split(":")[1] : null);
function styleName(v) {
  if (isChurch(v)) { const c = CHURCH.sets[churchSet(v)]; return c ? `우리 교회 · ${c.name}` : v; }
  return BARSTYLES[v] || v || "";
}
function themeOf(set) { return (S.church_theme || {})[set] || "original"; }
function themed(set, key) {  // 테마가 붙은 바 값(전체화면·그늘 바는 원본)
  const t = themeOf(set), f = key || "";
  return t !== "original" && !f.startsWith("special") && f !== "bible_full" ? `church:${set}:${key}:${t}` : `church:${set}:${key}`;
}
function slotBar(set, slot) { return (S.church_bars?.[set] || {})[slot] || CHURCH.defaults[set]?.[slot]; }
function churchSample(set, text) {  // 찬양 가사 견본(자리에서 고른 바 그대로)
  const key = slotBar(set, "lyrics") || "lyric_v7", s = slotSample(set, "lyrics", key), main = s.texts.find((x) => x.role === "main" || x.role === "가사");
  if (main && text) main.text = text;
  return s;
}
async function pickStyle(v) {  // 우리 교회 구성을 고르면 색(대표 색)도 그 구성 색으로 모두
  const c = CHURCH.sets[churchSet(v)];
  await saveSettings(c ? { bar_style: v, accent: c.accent } : { bar_style: v });
}
function slotPanel() {
  const set = churchSet(S.bar_style); if (!set || !CHURCH.sets[set]) return "";
  const th = themeOf(set), lk = slotBar(set, "lyrics") || "lyric_v7", sk = lk.startsWith("special") ? "lyric_v7" : lk;
  return `<div class="church-slots">${CHURCH.sets[set].y27 ? "" : `<div class="cs-head">${esc(CHURCH.sets[set].name)} 디자인 <em>고르면 아래 모든 자리 바에 같이 입혀져요 · 자리·색은 그대로</em></div>
    <div class="cs-themes">${Object.entries(CHURCH.themes || {}).map(([k, n]) => `<button class="cs-theme ${k === th ? "on" : ""}" data-theme="${k}">
      <div class="frame bg-camera">${slideHTML(slotSample(set, "lyrics", sk, k))}</div><span>${esc(n)}</span></button>`).join("")}</div>`}
    <div class="cs-head">${esc(CHURCH.sets[set].name)} 구성 <em>자리마다 다른 바를 고를 수 있어요 · 항목에서 따로 바꿀 수도 있어요</em></div>
    ${Object.entries(CHURCH.slots).map(([slot, d]) => { const cur = slotBar(set, slot); return `<label class="cs-row">
      <div class="frame bg-camera">${slideHTML(slotSample(set, slot, cur))}</div><span>${esc(d.name)}</span>
      <select class="bar-select" data-slot="${slot}">${(d.choices[set] || []).map((k) => `<option value="${k}" ${k === cur ? "selected" : ""}>${esc(CHURCH.bars[k])}${k === CHURCH.defaults[set][slot] ? " · 기본" : ""}</option>`).join("")}</select></label>`; }).join("")}</div>`;
}
function wireSlots(root) {
  const set = churchSet(S.bar_style);
  $$("[data-theme]", root).forEach((b) => (b.onclick = () => saveSettings({ church_theme: { ...(S.church_theme || {}), [set]: b.dataset.theme } })));
  $$("[data-slot]", root).forEach((el) => (el.onchange = () => {
    const all = { ...(S.church_bars || {}) }; all[set] = { ...(all[set] || {}), [el.dataset.slot]: el.value };
    saveSettings({ church_bars: all });
  }));
}
function itemSlot(it) {
  return { lyrics: "lyrics", bible: "bible", sermon: "note", title: "title" }[it.kind] || (it.kind === "label" ? ((it.text || "").trim() && (it.label || "").trim() ? "label_name" : "label") : null);
}
function altOpt(it) {  // 항목마다: 구성 안에서 다른 바
  const set = churchSet(it.bar || S.bar_style), slot = itemSlot(it);
  if (!set || !slot || (it.layout && it.layout !== "center")) return "";
  const list = CHURCH.slots[slot]?.choices[set] || [];
  return `<div class="opt"><span>바 모양 <em>${esc(CHURCH.sets[set].name)}</em></span><select class="bar-select" id="altSelect">
    <option value="">구성대로 (${esc(CHURCH.bars[slotBar(set, slot)] || "")})</option>
    ${list.map((k) => `<option value="${k}" ${it.bar_alt === k ? "selected" : ""}>${esc(CHURCH.bars[k])}</option>`).join("")}</select></div>`;
}

/* 12/8 자리별 견본: 바 그림 + 실제 글자(구성 색·테마 그대로) */
const SLOT_SAMPLE = {
  lyrics: { tag: "새찬송가 288장", main: "예수를 나의 구주 삼고\n성령과 피로써 거듭나니" },
  bible: { tag: "장절 1:16", num: "16", main: "성경 본문은 이 자리에\n두 줄까지 한 장에 나옵니다" },
  note: { tag: "말씀", main: "1. 우리는 시간과 물질의\n청지기로 살아야 합니다" },
  label_name: { main: "대표기도", name: "홍길동 장로" },
  label: { main: "봉헌" },
  title: { main: "우리는 청지기입니다", sub: "야고보서 4:13-17" },
};
function slotSample(set, slot, key, theme) {
  const t = theme || themeOf(set), f = key || "";
  const bar = t !== "original" && !f.startsWith("special") && f !== "bible_full" ? `church:${set}:${key}:${t}` : `church:${set}:${key}`;
  const words = SLOT_SAMPLE[slot] || {};
  const texts = ((CHURCH.boxes || {})[set]?.[key] || []).filter((b) => words[b.role]).map((b) => ({ ...b, font: S.font, text: words[b.role] }));
  return { bar, texts };
}
