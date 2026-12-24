/* 배경 만들기 화면: 스타일·색 고르기, 움직이는 미리보기, 1920×1080 mp4 저장(장마다 그려서 서버의 ffmpeg로 보냄). */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const TAU = Math.PI * 2, FPS = 30;
const st = { style: 1, colors: MOTION_PALETTES[0].c.slice(), pal: "dawn", mult: 1, bright: 1, dark: 1, seconds: 20, grain: true, seed: 0 };
try { Object.assign(st, JSON.parse(localStorage.getItem("motion") || "{}")); } catch (e) { /* 저장 못 해도 기본값으로 */ }
const save = () => { try { localStorage.setItem("motion", JSON.stringify(st)); } catch (e) { /* 무시 */ } };

let view, thumbs, saving = false;
try {
  view = new MotionRenderer($("#moView"));
  const tc = document.createElement("canvas"); tc.width = 320; tc.height = 180;
  thumbs = new MotionRenderer(tc, true);
} catch (e) {
  $(".mo-stage").insertAdjacentHTML("afterend", `<div class="mo-done err">미리보기를 열 수 없어요: ${e.message}</div>`);
}

function renderStyles() {
  $("#moStyleList").innerHTML = MOTION_STYLES.map((s) => `<button class="mo-card ${s.id === st.style ? "on" : ""}" data-id="${s.id}">
    <canvas width="224" height="126"></canvas><span><b>${s.name}</b><small>${s.sub}</small></span></button>`).join("");
  $$(".mo-card").forEach((b) => {
    b.onclick = () => { st.style = +b.dataset.id; save(); $$(".mo-card").forEach((x) => x.classList.toggle("on", x === b)); };
    if (thumbs) {
      thumbs.draw(1.3, { ...st, style: +b.dataset.id, grain: false });
      b.querySelector("canvas").getContext("2d").drawImage(thumbs.c, 0, 0, 224, 126);
    }
  });
}
function renderPalettes() {
  $("#moPalettes").innerHTML = MOTION_PALETTES.map((p) => `<button class="mo-pal ${p.id === st.pal ? "on" : ""}" data-id="${p.id}">
    <i style="background:linear-gradient(135deg,${p.c[0]},${p.c[1]} 55%,${p.c[2]})"></i>${p.name}</button>`).join("");
  $$(".mo-pal").forEach((b) => (b.onclick = () => {
    const p = MOTION_PALETTES.find((x) => x.id === b.dataset.id);
    st.pal = p.id; st.colors = p.c.slice(); syncColors(); renderPalettes(); renderStyles(); save();
  }));
}
function syncColors() { ["#moC1", "#moC2", "#moC3"].forEach((id, i) => ($(id).value = st.colors[i])); }
["#moC1", "#moC2", "#moC3"].forEach((id, i) => ($(id).oninput = (e) => { st.colors[i] = e.target.value; st.pal = ""; renderPalettes(); save(); }));
$("#moC3").onchange = () => renderStyles();
$$(".seg[data-k]").forEach((g) => {
  const k = g.dataset.k;
  $$("button", g).forEach((b) => {
    b.classList.toggle("on", String(st[k]) === b.dataset.v);
    b.onclick = () => { st[k] = +b.dataset.v; $$("button", g).forEach((x) => x.classList.toggle("on", x === b)); save(); lyricPos(); };
  });
});
$("#moBright").value = st.bright;
$("#moBright").oninput = (e) => { st.bright = +e.target.value; save(); };
$("#moGrain").checked = st.grain;
$("#moGrain").onchange = (e) => { st.grain = e.target.checked; save(); };
$("#moShowLyric").onchange = lyricPos;
$("#moShuffle").onclick = () => { st.seed = Math.round(Math.random() * 97) + 1; save(); renderStyles(); };
function lyricPos() {
  const el = $("#moLyric");
  el.hidden = !$("#moShowLyric").checked;
  el.classList.toggle("bottom", st.dark === 2);
}

const t0 = performance.now();
function loop(now) {
  if (view && !saving) view.draw((((now - t0) / 1000) / st.seconds % 1) * TAU, st);
  requestAnimationFrame(loop);
}

async function saveVideo() {
  if (saving || !view) return;
  const name = $("#moName").value.trim() || "배경";
  const frames = st.seconds * FPS;
  const btn = $("#moSave"), prog = $("#moProg"), done = $("#moDone");
  done.hidden = true; prog.hidden = false; btn.disabled = true; saving = true;
  const setP = (i, msg) => { $("#moProgBar").style.width = `${(i / frames) * 100}%`; $("#moProgText").textContent = msg; };
  try {
    const r = await fetch("/api/motion/start", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, fps: FPS, frames, to_pp: $("#moToPP").checked }) });
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || "시작 못 함");
    const c = document.createElement("canvas"); c.width = 1920; c.height = 1080;
    const big = new MotionRenderer(c, true);
    for (let i = 0; i < frames; i++) {
      big.draw((i / frames) * TAU, st);
      const blob = await new Promise((res) => c.toBlob(res, "image/jpeg", 0.93));
      const fr = await fetch(`/api/motion/frame/${j.job}`, { method: "POST", body: blob });
      if (!fr.ok) throw new Error((await fr.json()).error || "저장 중 멈춤");
      if (i % 5 === 0) setP(i, `그리는 중 ${i + 1} / ${frames}장`);
    }
    setP(frames, "영상으로 묶는 중…");
    const fin = await fetch(`/api/motion/finish/${j.job}`, { method: "POST" });
    const out = await fin.json();
    if (!fin.ok) throw new Error(out.error || "영상 만들기 실패");
    done.className = "mo-done";
    done.innerHTML = `저장했어요 · ${out.size_mb}MB<br><small>${out.path}</small>${out.pp_path ? `<br><small>ProPresenter: ${out.pp_path}</small>` : ""}
      <button class="btn ghost" id="moReveal">폴더 열기</button>`;
    $("#moReveal").onclick = () => fetch("/api/reveal", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: out.folder }) });
  } catch (e) {
    done.className = "mo-done err"; done.textContent = `저장하지 못했어요: ${e.message}`;
  } finally {
    done.hidden = false; prog.hidden = true; btn.disabled = false; saving = false;
  }
}
$("#moSave").onclick = saveVideo;

syncColors(); renderPalettes(); renderStyles(); lyricPos();
requestAnimationFrame(loop);
