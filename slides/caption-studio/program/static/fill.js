/* 첫 화면(이번 주 예배 카드)과 빈칸 채우기.
   원칙(12/22, 다른 프로그램 비교 + 제미나이 검토): 틀은 정해져 있고 바뀌는 칸만 보인다 · 바뀌는 칸은 늘 빈 채로 시작 · 주보에서 미리 채우고 사람은 확인 · 다 못 채워도 저장된다. */
const WEEK = ["일", "월", "화", "수", "목", "금", "토"];
const dayText = (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}월 ${d.getDate()}일 ${d.getDay() ? WEEK[d.getDay()] + "요일" : "주일"}`; };

/* ---------- 첫 화면 ---------- */
let homeWeek = 0;
async function renderHome(ed) {
  const other = START.filter((x) => !x.first), now = screenPick();
  const choose = async (k) => { screenNow = k; if (!HOME.cards && S.screen_pick !== k) { await api("/api/settings", { method: "PUT", body: { screen_pick: k } }); S.screen_pick = k; } renderHome(ed); };
  if (!now) {   // 처음 켰을 때: 이것부터 고른다
    ed.innerHTML = `<div class="home-in ask"><h1>자막을 어디에 띄우나요?</h1><p>화면 모양이 달라져요. 나중에 예배마다 바꿀 수 있어요.</p><div class="screen-cards big" id="homeScreen"></div></div>`;
    screenCards($("#homeScreen", ed), "", choose); return;
  }
  ed.innerHTML = `<div class="home-in"><h2 class="first"><i>1</i>어디에 띄우나요?</h2><div class="screen-cards" id="homeScreen"></div>
    <h1><i>2</i>${HOME.cards ? "어떤 예배를 만들까요?" : "예배 자막을 만들어 볼까요?"}</h1>
    ${HOME.cards ? `<div class="wk"><button data-wk="0">이번 주</button><button data-wk="1">다음 주</button><button data-wk="2">그다음 주</button></div><div class="wk-cards" id="wkCards"></div><h2>다른 방법으로 만들기</h2>` : `<p>어떻게 시작할지 골라 주세요. 만든 뒤에는 언제든 고칠 수 있어요.</p>`}
    <div class="start-cards ${HOME.cards ? "small" : ""}"></div></div>`;
  screenCards($("#homeScreen", ed), now, choose);
  const box = $(".start-cards", ed); box.innerHTML = other.map((x, i) => `<button data-start="${i}"><b>${esc(x.t)}</b><small>${esc(x.s)}</small></button>`).join("");
  $$("[data-start]", box).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); other[+b.dataset.start].go(); }));
  if (!HOME.cards) return;
  $$("[data-wk]", ed).forEach((b) => { b.classList.toggle("on", +b.dataset.wk === homeWeek); b.onclick = () => { homeWeek = +b.dataset.wk; renderHome(ed); }; });
  await saving; const list = await HOME.cards(homeWeek), wrap = $("#wkCards"); if (!wrap) return;
  wrap.innerHTML = list.map((c, i) => { const pct = c.started && c.total ? Math.round((c.total - c.missing) / c.total * 100) : 0;
    return `<button data-c="${i}" class="${c.started ? (c.missing ? "going" : "ok") : ""}"><span>${dayText(c.date)}</span><b>${esc(c.title)}</b><i style="--p:${pct}%"></i><small>${!c.started ? "아직 시작 전" : c.missing ? `빈칸 ${c.missing}개 남음` : "모두 채웠어요"}</small></button>`; }).join("");
  $$("[data-c]", wrap).forEach((b) => (b.onclick = () => openCard(list[+b.dataset.c])));
}
async function openCard(c) {
  const want = screenPick();
  if (c.started && (await loadService(c.key))) { if (want === "full" && !isFull()) toast("전에 「카메라 위 자막」으로 시작한 예배예요", { label: "화면 가득으로 바꾸기", go: () => setScreen({ screen: "full" }) }); return; }
  const r = await HOME.start(c); if (!r.ok) { toast(r.data?.error || "예배를 열지 못했어요"); return; }
  const d = r.data; d.items.forEach((x) => { x.id = uid(); x.enabled = true; });
  await useService({ title: d.title, date: d.date, items: d.items, info: d.info, preset: d.preset });
}

/* ---------- 빈칸 채우기 ---------- */
const LOCAL = {};   // 우리 교회 전용(local.js): post, 주보, 원고
let fillBusy = "", fillNotes = [], drive = null, driveFor = "";
const groupsOf = () => { const g = []; svc.items.forEach((x) => (x.join && g.length ? g[g.length - 1].push(x) : g.push([x]))); return g; };
const G = { bible: () => svc.items.find((x) => x.kind === "bible" && svc.items[svc.items.indexOf(x) - 1]?.label === "성경봉독") || svc.items.find((x) => x.kind === "bible"), title: () => svc.items.find((x) => x.kind === "title") };
function infoOf() {   // 설교 제목·본문·설교자(없던 예배는 제목 항목에서 읽어 옴)
  if (!svc.info) { const t = G.title(), [a, b] = (t?.sub || "").split("|").map((x) => x.trim()); svc.info = { 설교제목: t?.text || "", 본문: G.bible()?.ref || a || "", 쪽수: "", 설교자: b || "" }; }
  return svc.info;
}
function syncSermon() {
  const I = infoOf(), t = G.title(), lab = svc.items.find((x) => x.label === "성경봉독");
  if (t) { t.text = I.설교제목; t.sub = [I.본문, I.설교자].filter(Boolean).join("  |  "); }
  if (lab) lab.text = I.본문 ? I.본문 + (I.쪽수 ? ` (${I.쪽수.replace(/[()]/g, "")})` : "") : "";
  svc.items.filter((x) => x.follow === "설교자").forEach((x) => (x.text = I.설교자));
  [t, lab, ...svc.items.filter((x) => x.follow)].forEach((x) => x && delete slidesCache[x.id]);
}
function kindOfRow([h, ...rest]) {
  if (h.fixed && !lacks(h)) return "fixed";
  if (h.kind === "lyrics") return "song";
  if (h.kind === "label" && rest.some((x) => x.kind === "lyrics")) return "team";
  if (h.kind === "label" && (h.label === "성경봉독" || h.follow)) return "sermon";
  if (h.kind === "label") return h.need || (h.text || "").trim() || lacks(h) ? "name" : "fixed";
  if (h.kind === "title" || h.kind === "sermon") return "sermon";
  if (h.kind === "picture") return /^교독문/.test(h.title || "") ? "resp" : (h.pics || []).length ? "fixed" : "open";
  if (h.kind === "page") return /소식/.test(h.title || "") ? "text" : lacks(h) ? "open" : "fixed";
  if (h.kind === "prayer") return "text";
  if (h.kind === "bible") return "ref";
  if (h.kind === "cover") return "fixed";
  return "open";
}
const rowName = (h) => ({ lyrics: h.part || "찬양", label: h.label || "순서", picture: "교독문", page: h.title || "글", prayer: "기도 명단", bible: "성경", video: "영상" }[h.kind] || itemTitle(h));
/* 찬양이 여러 곡일 때 어느 자리인지: 이어진 곡은 「2번째 곡」, 떨어진 곡은 「묵상기도 다음」 */
function place(r) {
  const g = groupsOf(), i = g.indexOf(g.find((x) => x[0] === r[0])), song = (x) => x && x[0].kind === "lyrics"; let a = i; while (song(g[a - 1])) a--; let b = i; while (song(g[b + 1])) b++;
  const p = g[a - 1], name = !p ? "" : p[0].kind === "cover" ? "예배 전" : p[0].kind === "title" || p[0].kind === "sermon" ? "설교 다음" : `${p[0].kind === "label" ? p[0].label : p[0].kind === "page" || p[0].kind === "picture" ? (p[0].title || "").replace(/\s*\d+번/, "") : itemTitle(p[0])} 다음`;
  return b > a ? `${i - a + 1}번째 곡` : name;
}
const okText = (it) => { const has = (it.text || "").trim() || (it.pics || []).length, btn = (x) => ` <button class="link" data-see="${it.id}">${x}</button>`, song = it.kind === "lyrics";
  if (!has) return it.note || (song && (it.q || it.title)) ? `<span class="warn">${esc(it.note || "가사가 아직 없어요")}</span>${btn(song ? "가사 붙여넣기" : "열어서 넣기")}` : "";
  return `${it.note ? `<span class="warn">${esc(it.note)}</span>` : `<span class="good">✓ ${it.kind === "picture" ? `${it.pics.length}장` : "가사 들어감"}</span>`}${btn("보기·고치기")}`; };

function renderReady() {
  const b = $("#btnBoard"), g = groupsOf().filter((x) => x[0].enabled !== false), need = g.filter((r) => r.some(lacks)).length;
  b.hidden = !g.length; if (!g.length) return;
  b.className = `ready ${need ? "" : "done"} ${selId ? "" : "on"}`;
  b.innerHTML = `<span>${need ? `빈칸 ${need}개 채우기` : "모두 채웠어요"}</span><i style="--p:${Math.round((g.length - need) / g.length * 100)}%"></i>`;
  const h = $("#fillLeft"); if (h) h.innerHTML = need ? `빈칸 <b>${need}개</b> 남았어요. 닫아도 저장돼 있어요` : "모두 채웠어요. 한 장씩 넘겨 보세요";
  const go = $("#fillReview"); if (go) go.className = `btn big ${need ? "soft" : "primary"}`;
}
$("#btnBoard").onclick = () => select(null);

function renderBlanks(ed) {
  const I = infoOf(), g = groupsOf(), rows = g.map((r) => [kindOfRow(r), r]), old = $(".fill-page", ed), y = old ? old.scrollTop : fillAt.key === svc.title + svc.date ? fillAt.y : 0;
  const fixed = rows.filter(([k]) => k === "fixed"), vary = rows.filter(([k]) => !["fixed", "sermon"].includes(k)), hasSermon = rows.some(([k]) => k === "sermon"), ser = svc.items.filter((x) => x.kind === "sermon" && !x.spare && !x.ceremony && (x.text || "").trim());
  const inp = (f, ph, cls = "") => `<input data-info="${f}" value="${esc(I[f])}" placeholder="${esc(ph)}" class="${cls}" spellcheck="false">`;
  const row = ([k, r]) => {
    const h = r[0], off = h.enabled === false, song = r.find((x) => x.kind === "lyrics"), st = (it) => `<div class="st" data-st="${it.id}">${okText(it, it.note)}</div>`;
    const f = k === "song" ? `<input data-song="${h.id}" value="${esc((h.text || "").trim() ? h.title : h.q ?? h.title)}" placeholder="${LOCAL.band?.(svc) && !h.q && !h.title ? "콘티를 보고 곡 제목" : "찬송가 번호나 곡 제목"}" spellcheck="false">${st(h)}`
      : k === "team" ? `<input data-name="${h.id}" value="${esc(h.text)}" placeholder="이름이나 팀"><input data-song="${song.id}" value="${esc(song.q ?? song.title)}" placeholder="곡 제목" spellcheck="false">${st(song)}`
      : k === "name" ? `<input data-name="${h.id}" value="${esc(h.text)}" placeholder="이름과 직분">`
      : k === "resp" ? `<input data-resp="${h.id}" value="${esc((h.title || "").replace(/\D/g, ""))}" placeholder="번호" inputmode="numeric" class="num">${st(h)}`
      : k === "ref" ? `<input data-ref="${h.id}" value="${esc(h.ref)}" placeholder="예: 시편 23:1-3">${st(h)}`
      : k === "text" ? `<textarea data-long="${h.id}" rows="4" placeholder="${h.kind === "prayer" ? "한 줄에 한 사람\n김새빛 집사님 허리 수술 회복" : "주보의 소식을 그대로 붙여넣으세요\n1. 제목\n내용"}">${esc((h.text || "").replace(/\n---\n/g, "\n"))}</textarea>${h.kind === "prayer" && LOCAL.prayers ? `<div class="st" data-st="${h.id}"><button class="link" data-prayers="${h.id}">수요기도회 PPT에서 가져오기</button></div>` : ""}`
      : `<button class="link" data-see="${h.id}">${lacks(h) ? "열어서 채우기" : "보기·고치기"}</button>`;
    return `<li class="fr ${off ? "off" : r.some(lacks) ? "hole" : ""}" data-g="${h.id}"><b>${esc(rowName(h))}${k === "song" && place(r) ? `<small>${esc(place(r))}</small>` : ""}${h.from ? `<em>${esc(h.from)}</em>` : ""}</b><div class="ff">${off ? "<small>이번 주에는 빼요</small>" : f}</div><button class="link skip" data-skip="${h.id}">${off ? "다시 넣기" : "이번 주 빼기"}</button></li>`;
  };
  ed.innerHTML = `<div class="fill-page"><div class="fill-top"><h1>${esc(svc.title)}</h1><span>${svc.date ? dayText(svc.date) : ""}</span></div>${isFull() ? `<div class="note full-note">프로젝터·TV에 화면 가득 띄우는 용도로 만들고 있어요. <button class="link" id="fullSet">모양 고르기</button></div>` : ""}<div id="fillBar"></div>
    ${fillNotes.length ? `<div class="note">${fillNotes.map(esc).join("<br>")} <button class="link" id="noteOff">확인했어요</button></div>` : ""}
    ${hasSermon ? `<h2>설교</h2><div class="sermon-box ${I.from ? "from" : ""}">
      <label class="w"><span>제목</span>${inp("설교제목", "설교 제목")}</label><label><span>본문</span>${inp("본문", "예: 누가복음 2:36-39")}</label>
      <label class="s"><span>쪽수</span>${inp("쪽수", "신약 90쪽")}</label><label><span>설교자</span>${inp("설교자", "이름과 직분")}</label>
      <div class="st" id="bibleSt">${bibleStatus()}</div>
      <div class="ser">${ser.length ? `<span class="good">✓ 설교 중 자막 들어감</span> <button class="link" data-see="${ser[0].id}">보기·고치기</button>` : serOpen ? `<textarea id="serText" rows="5" placeholder="설교 중에 띄울 구절과 문장을 붙여넣으세요\n누가복음 2:36\n\n1. 첫째 대지"></textarea><button class="btn tool" id="serPut">넣기</button>`
        : `설교 중에 띄울 구절과 문장: ${drive?.sermon ? `<button class="link" id="serDrive">드라이브 원고에서 가져오기</button> · ` : ""}<button class="link" id="serOpen">붙여넣기</button> <small>없으면 제목만 나와요</small>`}</div></div>` : ""}
    ${g.length ? `<h2>이번 주에 바뀌는 것</h2><ol class="form-rows">${vary.map(row).join("")}</ol>` : `<p class="form-hello">아직 순서가 없어요.<br>왼쪽 아래 「항목 추가」에서 찬양, 성경, 이름 자막을 하나씩 넣어 주세요.</p>`}
    ${fixed.length ? `<details class="same"><summary>늘 같은 순서 ${fixed.length}개는 이미 들어 있어요</summary><p>${fixed.map(([, r]) => `<button class="link" data-see="${r[0].id}">${esc(r[0].kind === "label" ? r[0].label : itemTitle(r[0]))}</button>`).join(" ")}</p></details>` : ""}
    <div class="fill-more"><button class="link" id="moreItem">＋ 다른 순서 넣기</button><button class="link" id="askCopy">빠진 것을 카톡 글로 복사</button></div></div>
    <div class="fill-foot"><span id="fillLeft"></span><button class="btn big soft" id="fillReview">검토하기</button></div>`;
  const pg = $(".fill-page", ed); pg.scrollTop = y; pg.onscroll = () => (fillAt = { key: svc.title + svc.date, y: pg.scrollTop });   // 항목을 열었다 돌아와도 보던 자리
  if ($("#fullSet")) $("#fullSet").onclick = openScreen;
  renderFillBar(); renderReady(); wireFill(ed); lookDrive();
}
let serOpen = false, fillAt = { key: "", y: 0 };
function bibleStatus() { const b = G.bible(); return !b ? "" : b.note ? `<span class="warn">${esc(b.note)}</span>` : (b.text || "").trim() ? `<span class="good">✓ 성경 본문 들어감</span> <button class="link" data-see="${b.id}">보기·고치기</button>` : ""; }

/* 주보가 왔는지 */
async function lookDrive() {
  const k = `${svc.date}|${svc.title}`; if (!LOCAL.materials || driveFor === k) return; driveFor = k; drive = null;
  const d = await LOCAL.materials(svc); if (driveFor !== k) return; const was = drive?.sermon; drive = d || { items: [] };
  renderFillBar(); if (drive.sermon !== was && !selId && !$("#editor :focus")) renderBlanks($("#editor"));
}
function renderFillBar() {
  const el = $("#fillBar"); if (!el || !LOCAL.fill) return; const b = drive?.items?.find((x) => x.name === "주보"), friday = /금요/.test(svc.title || "");
  el.innerHTML = fillBusy ? `<div class="fill-bar"><div class="spinner sm"></div><span><b>주보와 시트를 읽고 있어요</b> <small id="fillSec"></small></span></div>`
    : `<div class="fill-bar ${b?.file ? "in" : ""}"><span>${!drive ? "주보가 왔는지 보고 있어요…" : b?.file ? `<b>${infoOf().from ? "주보에서 채웠어요" : "주보가 와 있어요"}</b><small>${esc(b.file)}</small>` : friday ? "주보나 순서지가 있으면 넣어 주세요" : "<b>이번 주 주보는 아직 안 왔어요</b><small>먼저 아는 것부터 적어도 돼요</small>"}</span>
      ${b?.file ? `<button class="btn ${infoOf().from ? "tool" : "primary"}" id="fillGo">${infoOf().from ? "다시 읽기" : "주보 보고 채우기"}</button>` : `<button class="btn tool" id="fillPick">주보 파일 고르기</button>${friday || !drive ? "" : `<button class="btn tool" id="fillSheet">기도 순서 시트에서 채우기</button>`}`}${LOCAL.conti && !/1부/.test(svc.title || "") && svc.items.some((x) => x.kind === "lyrics" && !x.join) ? `<button class="btn tool" id="fillConti">콘티로 찬양 넣기</button>` : ""}${LOCAL.canCopy?.(svc) ? `<button class="btn tool" id="fillCopy">1부 내용 가져오기</button>` : ""}</div>`;
  if ($("#fillGo")) $("#fillGo").onclick = () => runFill(null);
  if ($("#fillPick")) $("#fillPick").onclick = () => pickFile(".pdf,.jpg,.jpeg,.png,.webp", runFill);
  if ($("#fillSheet")) $("#fillSheet").onclick = () => runFill(null);
  if ($("#fillConti")) $("#fillConti").onclick = () => LOCAL.conti(svc);
  if ($("#fillCopy")) $("#fillCopy").onclick = () => LOCAL.copyFrom1(svc);
}

/* 칸 하나 채우기 */
const byId = (id) => svc.items.find((x) => x.id === id);
function status(it) { const el = $(`[data-st="${it.id}"]`); if (el) { el.innerHTML = okText(it, it.note); wireSee(el); } const li = $(`.fr[data-g="${(groupsOf().find((r) => r.includes(it)) || [it])[0].id}"]`); if (li) li.classList.toggle("hole", (groupsOf().find((r) => r.includes(it)) || []).some(lacks)); }
async function after(it) { delete slidesCache[it.id]; peek = it.id; persist(); await loadSlides(it); if (!selId) { slideIdx = 0; renderPreview(); } renderItems(); status(it); }
async function setSong(it, q) {
  q = q.trim(); if ((it.text || "").trim() && (q === it.title || q === it.q)) return;
  it.q = q; it.note = ""; delete it.from; delete it.tweaks; delete it.tweaks_full; delete it.checked_score;
  if (!q) { it.title = it.text = ""; return after(it); }
  const el = $(`[data-st="${it.id}"]`); if (el) el.textContent = "찾는 중이에요…";
  const r = LOCAL.post ? await LOCAL.post("song", { q, date: svc.date }) : await findPlain(q);
  if (it.q !== q) return;
  Object.assign(it, { title: r.ok ? r.data.title : q, text: r.ok ? r.data.text : "" }); it.note = !it.text ? (r.data?.error || "라이브러리에 없는 곡이에요") : /CCM/.test(r.data.note || "") ? "인터넷 가사예요. 맞는지 봐 주세요" : "";
  if (!it.note) delete it.note; await after(it);
}
async function findPlain(q) { const h = (await SONG.from[0](q))[0]; if (!h) return { ok: false }; const x = await h.load(); return { ok: !x.error, data: { title: x.title, text: x.text, error: x.error } }; }
async function setBible(ref) {
  const b = G.bible(), I = infoOf(); I.본문 = ref.trim(); if (b) { b.ref = I.본문; b.text = ""; delete b.note; }
  if (b && I.본문 && LOCAL.post) { $("#bibleSt") && ($("#bibleSt").textContent = "본문을 가져오는 중이에요…"); const r = await LOCAL.post("bible", { ref: I.본문 }); if (r.ok) { b.ref = I.본문 = r.data.ref; b.text = r.data.text; } else b.note = r.data?.error || "본문을 가져오지 못했어요"; }
  syncSermon(); if (b) await after(b); else persist(); renderItems();
  const el = $('[data-info="본문"]'); if (el && document.activeElement !== el) el.value = I.본문; if ($("#bibleSt")) { $("#bibleSt").innerHTML = bibleStatus(); wireSee($("#bibleSt")); }
}
async function setResp(it, n) { n = n.replace(/\D/g, ""); delete it.note; if (!n) { it.pics = []; it.title = "교독문"; return after(it); } const el = $(`[data-st="${it.id}"]`); if (el) el.textContent = "가져오는 중이에요…"; const r = LOCAL.post ? await LOCAL.post("responsive", { number: n }) : { ok: false, data: { error: "그림을 직접 넣어 주세요" } }; Object.assign(it, r.ok ? { title: r.data.title, pics: r.data.pics } : { title: `교독문 ${n}번`, pics: [], note: r.data?.error }); await after(it); }
async function setLong(it, v) { it.text = v.trim(); if (it.kind === "page" && /^\s*\d+\s*[|.)]/m.test(v) && LOCAL.post) { const r = await LOCAL.post("news", { text: v }); if (r.ok) it.text = r.data.text; } await after(it); }
const setName = (it, v) => { it.text = v; delete it.from; delete slidesCache[it.id]; peek = it.id; persist(); schedulePreview(); status(it); const t = $(`.item[data-id="${it.id}"] .t`); if (t) t.textContent = itemTitle(it); };

function wireSee(root) { $$("[data-see]", root).forEach((b) => (b.onclick = async () => { await select(b.dataset.see); $("#editor textarea, #editor input")?.focus(); })); }
function wireFill(ed) {
  wireSee(ed);
  const look = (id) => { if (!id || peek === id) return; peek = id; slideIdx = 0; const it = byId(id); if (it) loadSlides(it).then(renderPreview); };
  $$("[data-info]", ed).forEach((x) => { const f = x.dataset.info; x.onfocus = () => look((f === "본문" || f === "쪽수" ? svc.items.find((y) => y.label === "성경봉독") : G.title())?.id);
    if (f === "본문") { x.onchange = () => setBible(x.value); } else x.oninput = () => { infoOf()[f] = x.value; syncSermon(); persist(); schedulePreview(); renderReady(); }; });
  $$("[data-song]", ed).forEach((x) => { const it = byId(x.dataset.song); x.onfocus = () => look(it.id); x.onchange = () => setSong(it, x.value); });
  $$("[data-name]", ed).forEach((x) => { const it = byId(x.dataset.name); x.onfocus = () => look(it.id); x.oninput = () => setName(it, x.value); });
  $$("[data-resp]", ed).forEach((x) => { const it = byId(x.dataset.resp); x.onfocus = () => look(it.id); x.onchange = () => setResp(it, x.value); });
  $$("[data-ref]", ed).forEach((x) => { const it = byId(x.dataset.ref); x.onfocus = () => look(it.id); x.onchange = async () => { it.ref = x.value.trim(); it.text = ""; delete it.note; const r = it.ref && LOCAL.post ? await LOCAL.post("bible", { ref: it.ref }) : null; if (r?.ok) { it.ref = r.data.ref; it.text = r.data.text; } else if (r) it.note = r.data?.error; await after(it); }; });
  $$("[data-long]", ed).forEach((x) => { const it = byId(x.dataset.long); x.onfocus = () => look(it.id); x.onchange = () => setLong(it, x.value); });
  $$("input", ed).forEach((x) => (x.onkeydown = (e) => { if (e.key !== "Enter" || e.isComposing) return; const all = $$(".fill-page input, .fill-page textarea", ed), n = all[all.indexOf(x) + 1]; x.blur(); n?.focus(); }));   // 엔터 = 다음 칸
  $$("[data-skip]", ed).forEach((b) => (b.onclick = () => { const r = groupsOf().find((y) => y[0].id === b.dataset.skip), on = r[0].enabled === false; r.forEach((y) => (y.enabled = on)); persist(); renderItems(); renderBlanks(ed); if (!on) toastUndo(`「${rowName(r[0])}」을 이번 주에는 빼요`); }));
  if ($("#noteOff")) $("#noteOff").onclick = () => { fillNotes = []; renderBlanks(ed); };
  if ($("#serOpen")) $("#serOpen").onclick = () => { serOpen = true; renderBlanks(ed); $("#serText").focus(); };
  if ($("#serPut")) $("#serPut").onclick = async () => { const t = $("#serText").value.trim(); if (!t) return; const r = LOCAL.post ? await LOCAL.post("sermon", { text: t }) : { ok: true, data: { text: t } }; serOpen = false; putSermon([{ kind: "sermon", title: "말씀", text: r.ok ? r.data.text : t }]); };
  if ($("#serDrive")) $("#serDrive").onclick = async (e) => { e.target.textContent = "가져오는 중이에요…"; const r = await LOCAL.post("sermon_folder", { key: drive.sermon }); if (r.ok) putSermon(r.data); else { toast(r.data?.error); renderBlanks(ed); } };
  $$("[data-prayers]", ed).forEach((b) => (b.onclick = async () => { b.textContent = "가져오는 중이에요…"; const it = byId(b.dataset.prayers), r = await LOCAL.prayers(svc); if (!r.ok) { b.textContent = "수요기도회 PPT에서 가져오기"; toast(r.data?.error || "가져오지 못했어요"); return; } it.text = r.data.text; it.from = "수요 PPT"; await after(it); renderBlanks(ed); toastUndo(`「${r.data.file}」 마지막 장 명단을 넣었어요`); }));
  $("#moreItem").onclick = (e) => { e.stopPropagation(); $("#addMenu").hidden = false; };
  $("#fillReview").onclick = () => openReview();
  $("#askCopy").onclick = async () => { const l = groupsOf().filter((r) => r[0].enabled !== false && r.some(lacks)).map((r) => `- ${rowName(r[0])}`); if (!l.length) { toast("빠진 것이 없어요"); return; }
    try { await navigator.clipboard.writeText(`${dayText(svc.date)} ${svc.title} 자막에 아직 없는 것입니다. 보내 주시면 바로 넣겠습니다.\n${l.join("\n")}`); toast("복사했어요. 카톡에 붙여넣으세요"); } catch (e) { toast("복사하지 못했어요"); } };
}
function putSermon(list) {
  svc.items = svc.items.filter((x) => !(x.kind === "sermon" && x.join && !x.ceremony && !(x.text || "").trim()));   // 비어 있던 설교 자막 자리는 새것으로
  const t = G.title(), at = svc.items.indexOf(t) + 1; list.forEach((x, i) => svc.items.splice(at + i, 0, { ...x, id: uid(), enabled: true, join: true, ...(t?.bar && ["sermon", "page"].includes(x.kind) ? { bar: t.bar } : {}) }));
  const say = list.flatMap((x) => x.script_notes || []); svc.items.forEach((x) => delete x.script_notes); if (say.length) fillNotes = [...fillNotes, ...say];
  persist(); renderItems(); renderBlanks($("#editor")); toastUndo("설교 중 자막을 넣었어요");
}

/* 주보·시트의 어느 칸인지 찾을 때 쓰는 자리 이름(이어진 곡이면 묶음 앞의 순서) */
function placeName(h) { const g = groupsOf(), i = g.findIndex((x) => x[0] === h); let a = i; while (a > 0 && g[a - 1][0].kind === "lyrics") a--; const p = g[a - 1]; return !p ? "" : p[0].kind === "cover" ? "예배 전" : p[0].kind === "label" ? p[0].label : p[0].title || itemTitle(p[0]); }
/* 주보 보고 채우기: 비어 있는 칸만 */
async function runFill(file) {
  const me = svc, t0 = Date.now(), rows = groupsOf().filter((r) => r[0].enabled !== false).map((r) => [kindOfRow(r), r]).filter(([k, r]) => ["song", "team", "name", "resp", "text"].includes(k) || r[0].label === "성경봉독");
  const ask = rows.map(([k, [h]]) => ({ kind: h.label === "성경봉독" ? "성경" : k === "song" ? (h.part === "결단찬양" ? "결단찬양" : "찬양") : k === "team" ? h.label : k === "resp" ? "교독문" : k === "text" ? (h.kind === "page" ? "교회소식" : "-") : "순서", label: h.label || "", name: k === "name", after: k === "song" ? placeName(h) : "", v: k === "song" ? h.title || "" : h.text || "" }));
  fillBusy = "1"; renderFillBar(); const tick = setInterval(() => { const s = $("#fillSec"); if (s) s.textContent = `${Math.round((Date.now() - t0) / 1000)}초 · 보통 30초쯤 걸려요`; }, 500);
  const r = await LOCAL.fill({ date: svc.date, title: svc.title, preacher: infoOf().설교자, rows: ask }, file).catch(() => ({ ok: false })); clearInterval(tick); fillBusy = "";
  if (svc !== me) return;
  if (!r.ok) { renderFillBar(); toast(r.data?.error || "주보를 읽지 못했어요. 칸을 직접 채워 주세요"); return; }
  const I = infoOf(), d = r.data; let n = 0; const put = (f, v) => { if (v && !I[f]) { I[f] = v; n++; return true; } };
  put("설교제목", d.info.설교제목); put("설교자", d.info.설교자); const at = rows.findIndex(([, r]) => r[0].label === "성경봉독"), bi = d.rows.find((x) => x.n === at) || {}; put("쪽수", bi.v2); const ref = put("본문", bi.v || d.info.본문); syncSermon();
  const jobs = [];
  d.rows.forEach((x) => { const y = rows[x.n]; if (!y) return; const [k, [h, ...rest]] = y, tag = (it) => { it.from = x.from || "주보"; n++; };
    if (k === "song" && x.v && !(h.text || "").trim() && !h.title) jobs.push(setSong(h, x.v).then(() => tag(h)));
    if (k === "name" && x.v && !(h.text || "").trim()) { h.text = x.v; tag(h); delete slidesCache[h.id]; }
    if (k === "resp" && x.v && !(h.pics || []).length) jobs.push(setResp(h, x.v).then(() => tag(h)));
    if (k === "text" && x.text && !(h.text || "").trim()) jobs.push(setLong(h, x.text).then(() => tag(h)));
    if (k === "team") { if (x.v && !(h.text || "").trim()) { h.text = x.v; tag(h); } const s = rest.find((z) => z.kind === "lyrics"); if (x.v2 && s && !s.title) jobs.push(setSong(s, x.v2).then(() => tag(h))); } });
  if (ref) jobs.push(setBible(I.본문)); await Promise.all(jobs); const sheetOnly = /시트/.test(d.file || ""); if (!sheetOnly) I.from = "주보"; fillNotes = d.notes || []; persist();
  peek = G.title()?.id || peek; await Promise.all(svc.items.map(loadSlides)); renderItems(); renderBlanks($("#editor")); $(".fill-page").scrollTop = 0; renderPreview();
  toastUndo(n ? `${sheetOnly ? "시트" : "주보"}에서 ${n}칸을 채웠어요. 한 번 맞춰 봐 주세요` : "새로 채울 것을 찾지 못했어요");
}
