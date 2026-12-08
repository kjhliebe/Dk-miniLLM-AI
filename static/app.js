/* DK-Tamagotchi-AI v0.4 — 화면 로직 */
"use strict";

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fmt = (n) => (n === null || n === undefined ? "-" : Number(n).toLocaleString("ko-KR"));
const nl2br = (text) => escapeHtml(text).replace(/\n/g, "<br>");

let lastSteps = -1;
let lastMilestones = "";
let lastReply = "";
let animating = false;
let brain = "blank";
let booksSig = "";
const BOOK_ICON = { ".pdf": "📕", ".md": "📄", ".txt": "📗" };

/* ------------------------------------------------ 캐릭터 고르기 */
const ART = window.DKCharacters;
const FRIEND_STORE = "dk.friend";
let friends = Object.keys(ART.SPECIES_ART).map((key) => ({
  key,
  ...{ name: ART.SPECIES_ART[key].name, kind: ART.SPECIES_ART[key].kind, tagline: "", emoji: ART.SPECIES_ART[key].emoji },
}));
let currentSpecies = localStorage.getItem(FRIEND_STORE) || "gwangma";
if (!ART.SPECIES_ART[currentSpecies]) currentSpecies = "gwangma";
let friendMeta = {};
let friendSync = null; // 친구 저장 요청이 오가는 동안 화면을 되돌리지 않기 위한 표시

function sceneOf(key) {
  const sp = ART.SPECIES_ART[key];
  return (sp && sp.theme) || "wuxia";
}

/* 캐릭터에 맞춰 무대 배경을 바꿉니다 */
function applyScene(key) {
  const stage = $("pet-stage");
  if (!stage) return;
  const theme = sceneOf(key);
  stage.dataset.scene = theme;
  const tag = $("stage-tag");
  const meta = (ART.THEMES && ART.THEMES[theme]) || null;
  if (tag && meta) tag.textContent = `${meta.emoji || ""} ${meta.label}`.trim();
}

function friendName(key) {
  return (friendMeta[key] && friendMeta[key].name) || (ART.SPECIES_ART[key] && ART.SPECIES_ART[key].name) || key;
}

function renderFriendPills() {
  const box = $("friend-pills");
  if (!box) return;
  const signature = friends.map((f) => f.key).join(",");
  if (box.dataset.signature !== signature) {
    box.dataset.signature = signature;
    box.innerHTML = friends
      .map(
        (f) => `<button class="friend-pill" type="button" data-species="${escapeHtml(f.key)}"
          title="${escapeHtml(f.tagline || f.kind || f.name)}" aria-pressed="false">
          <span class="pill-face">${ART.miniFace(f.key)}</span>
          <span class="pill-name">${escapeHtml(f.name)}</span>
        </button>`
      )
      .join("");
    box.querySelectorAll(".friend-pill").forEach((btn) => {
      btn.addEventListener("click", () => chooseFriend(btn.getAttribute("data-species")));
    });
  }
  box.querySelectorAll(".friend-pill").forEach((btn) => {
    const on = btn.getAttribute("data-species") === currentSpecies;
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  const hint = $("friend-hint");
  if (hint) {
    const meta = friendMeta[currentSpecies] || {};
    hint.textContent = meta.tagline ? `${meta.kind || ""} · ${meta.tagline}` : "모습을 골라 보세요";
  }
}

async function chooseFriend(key, persist = true) {
  if (!ART.SPECIES_ART[key]) return;
  currentSpecies = key;
  try {
    localStorage.setItem(FRIEND_STORE, key);
  } catch (_) {
    /* 저장소를 못 쓰는 브라우저는 서버(state.json)에만 남깁니다 */
  }
  renderFriendPills();
  applyScene(key);
  renderCharacter(true);
  if (!persist) return;
  friendSync = key;
  try {
    await api("/api/character", { method: "POST", body: JSON.stringify({ species: key }) });
    toast(`${friendName(key)}, 함께 키울래요!`);
  } catch (err) {
    toast("캐릭터 저장 실패: " + err.message);
  } finally {
    friendSync = null;
  }
}

async function loadFriends() {
  try {
    const data = await api("/api/characters");
    if (Array.isArray(data.items) && data.items.length) {
      friends = data.items;
      friendMeta = {};
      data.items.forEach((f) => (friendMeta[f.key] = f));
      if (data.current && ART.SPECIES_ART[data.current]) currentSpecies = data.current;
      if (!ART.SPECIES_ART[currentSpecies]) currentSpecies = data.items[0].key;
      applyScene(currentSpecies);
      renderFriendPills();
    }
  } catch (err) {
    console.warn("캐릭터 목록을 못 읽었어요", err);
    renderFriendPills();
  }
}

function renderCharacter(force = false) {
  const st = window.__state;
  if (!st) return;
  const wrap = $("char-wrap");
  if (!wrap) return;
  const key = `${currentSpecies}|${st.stage.key}|${st.mood.key}`;
  if (!force && wrap.dataset.key === key) return;
  wrap.dataset.key = key;
  wrap.dataset.stage = st.stage.key;
  wrap.dataset.species = currentSpecies;
  wrap.dataset.mood = st.mood.key;
  wrap.innerHTML = ART.charSVG(currentSpecies, st.stage.key, st.mood.key);
  applyScene(currentSpecies);
  const stage = $("pet-stage");
  if (stage) {
    const busy = st.mood.key === "eating" || st.mood.key === "excited";
    stage.classList.toggle("studying", busy);
    stage.classList.toggle("hungry", st.mood.key === "hungry");
  }
}

/* ------------------------------------------------ 캐릭터 (characters.js) */
/* ------------------------------------------------------------------ UI 도우미 */
let toastTimer = null;
function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2000);
}

function setBubble(text, pop = true) {
  const bubble = $("bubble");
  bubble.textContent = text || "…";
  if (pop) {
    bubble.classList.remove("pop");
    void bubble.offsetWidth;
    bubble.classList.add("pop");
  }
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...options,
  });
  let data = null;
  try {
    data = await res.json();
  } catch (_) {
    data = null;
  }
  if (!res.ok) {
    const detail = (data && (data.detail || data.message)) || `요청 실패 (${res.status})`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

/* ------------------------------------------------------------------ 상태 반영 */
function renderLadder(state) {
  const ladder = $("ladder");
  const active = state.stage.index;
  if (ladder.children.length !== 6) {
    ladder.innerHTML = state.stages
      .map(
        (s, i) =>
          `<div class="rung" data-i="${i}"><span class="e">${s.emoji}</span>${s.name}</div>`
      )
      .join("");
  }
  [...ladder.children].forEach((el, i) => {
    el.className = "rung" + (i === active ? " active" : i < active ? " done" : "");
  });
}

function renderInterview(milestones) {
  // 마일스톤이 10개까지 늘어나므로 최근 6개만 보여 준다 (가로 스크롤 방지)
  const done = milestones.filter((m) => m.answers).slice(-6);
  const key = done.map((m) => m.step).join(",");
  if (key === lastMilestones) return;
  lastMilestones = key;
  const box = $("interview");
  if (!done.length) {
    box.innerHTML = `<div class="muted small" style="padding:10px">아직 인터뷰가 없어요.</div>`;
    return;
  }
  const questions = done[0].answers.map((a) => a.q);
  const head = done
    .map(
      (m) =>
        `<th>${fmt(m.step)}스텝<span class="stage-tag">Loss ${m.loss} · ${escapeHtml(
          m.stage || ""
        )}</span></th>`
    )
    .join("");
  const rows = questions
    .map(
      (q, qi) =>
        `<tr><td>${q}</td>` +
        done
          .map((m) => {
            const answer = (m.answers[qi] && m.answers[qi].a) || "";
            return `<td>${answer ? escapeHtml(answer) : '<span class="empty-cell">·</span>'}</td>`;
          })
          .join("") +
        "</tr>"
    )
    .join("");
  box.innerHTML = `<table><thead><tr><th>질문</th>${head}</tr></thead><tbody>${rows}</tbody></table>`;
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderCheckpoints(items) {
  const box = $("ckpt-list");
  if (!items.length) {
    box.innerHTML = `<div class="none">저장된 체크포인트가 없어요.</div>`;
    return;
  }
  box.innerHTML = items
    .slice(0, 12)
    .map(
      (c) => `
      <div class="ckpt" data-name="${escapeHtml(c.name)}">
        <span><b>${fmt(c.steps)}</b>스텝 · Loss ${c.loss}
          <span class="meta">${c.label ? escapeHtml(c.label) + " · " : ""}${escapeHtml(c.created || "")}</span>
        </span>
        <button type="button" data-load="${escapeHtml(c.name)}">불러오기</button>
      </div>`
    )
    .join("");
  box.querySelectorAll("[data-load]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const name = btn.getAttribute("data-load");
      if (!confirm(`체크포인트를 불러올까요?\n${name}\n\n지금 키우던 상태는 사라져요.`)) return;
      try {
        const res = await api("/api/checkpoints/load", {
          method: "POST",
          body: JSON.stringify({ name }),
        });
        toast(`💾 불러왔어요 · ${fmt(res.steps)}스텝`);
        lastSteps = -1;
        lastMilestones = "";
        await loadState();
      } catch (err) {
        toast("불러오기 실패: " + err.message);
      }
    });
  });
}

/* ------------------------------------------------ ♾️ 무한 학습 */
function renderInfinite(state) {
  const cont = state.continuous || {};
  const btn = $("btn-infinite");
  if (!btn) return;
  const on = !!cont.on;
  btn.classList.toggle("on", on);
  btn.setAttribute("aria-pressed", on ? "true" : "false");
  $("infinite-sub").textContent = on ? `${fmt(cont.steps)}스텝 · ${fmt(cont.chunks)}묶음` : "꺼짐";
  const status = $("infinite-status");
  // 무한 학습 중에는 밥/자동 학습 버튼을 잠가 두 개가 서로 엇갈리지 않게 한다
  [...document.querySelectorAll(".feed")].forEach((btn) => {
    btn.disabled = on;
    btn.title = on ? "무한 학습 중에는 밥 버튼을 쓸 수 없어요" : "";
  });
  const autoBtn = $("btn-auto");
  if (autoBtn) {
    autoBtn.disabled = on;
    autoBtn.title = on ? "무한 학습 중에는 자동 학습을 쓸 수 없어요" : "";
  }
  if (on) {
    const rate = cont.steps_per_min ? ` · 분당 ${Math.round(cont.steps_per_min)}스텝` : "";
    status.innerHTML = `<b>${fmt(state.steps)}</b>스텝까지 자라는 중 · ${cont.chunk || 50}스텝씩${rate} · 자동 저장 ${fmt(cont.autosaves)}회`;
  } else {
    status.textContent = `켜면 손 안 대도 계속 자라요 (${cont.chunk || 50}스텝씩 · ${fmt(cont.autosave_every || 500)}스텝마다 자동 저장)`;
  }
}

function renderEndless(state) {
  const info = state.endless || {};
  const line = $("endless-line");
  if (!line) return;
  if (!info.reached) {
    line.hidden = true;
    return;
  }
  line.hidden = false;
  const best = info.best_loss != null ? ` · 최저 Loss ${Number(info.best_loss).toFixed(3)}` : "";
  line.textContent = `👑 말대꾸 이후 ${fmt(info.steps_since)}스텝 더${best} · 계속 자라는 중`;
}

/* ------------------------------------------------ 🧠 두뇌 / 올라마 */
function renderBrain(next) {
  brain = next === "smart" ? "smart" : "blank";
  [$("brain-blank"), $("brain-smart")].forEach((el) => el && el.classList.remove("on"));
  const active = brain === "smart" ? $("brain-smart") : $("brain-blank");
  if (active) {
    active.classList.add("on");
    active.setAttribute("aria-pressed", "true");
  }
  const other = brain === "smart" ? $("brain-blank") : $("brain-smart");
  if (other) other.setAttribute("aria-pressed", "false");
  const bar = $("ollama-bar");
  if (bar) bar.classList.toggle("hidden", brain !== "smart");
  const jamo = document.querySelector(".jamo-panel");
  if (jamo) jamo.classList.toggle("hidden", brain === "smart");
  const input = $("chat-input");
  if (input) {
    input.placeholder =
      brain === "smart"
        ? "똑똑한 모드: 무엇이든 물어보세요 (예: ESP32 PWM 핀?)"
        : "안녕? 하고 말을 걸어 보세요";
  }
  const title = document.querySelector(".card.chat h2 .muted");
  if (title) title.textContent = brain === "smart" ? "올라마 + 내 책장 · 웹" : "아기 AI와 대화";
  renderWebButton($("btn-web") && $("btn-web").classList.contains("on"));
}

async function setBrain(next, persist = true) {
  renderBrain(next);
  if (brain === "smart") loadOllama();
  if (!persist) return;
  try {
    await api("/api/brain", { method: "POST", body: JSON.stringify({ mode: brain }) });
    toast(brain === "smart" ? "🧠 똑똑한 모드 (올라마 + 내 책장)" : "🥚 백지 모드 (내가 키운 아기 GPT)");
  } catch (err) {
    toast("두뇌 전환 실패: " + err.message);
  }
}

async function loadOllama() {
  const bar = $("ollama-bar");
  const status = $("ollama-status");
  const select = $("ollama-model");
  if (!bar) return;
  try {
    const info = await api("/api/ollama");
    const names = (info.models || []).map((m) => m.name);
    const ok = !!info.online && names.length > 0;
    bar.classList.toggle("ok", ok);
    bar.classList.toggle("off", !ok);
    status.textContent = info.message || (ok ? "올라마 준비됨" : "올라마를 찾지 못했어요");
    status.title = [info.hint, info.host].filter(Boolean).join(" · ");
    const current = info.model || names[0] || "";
    select.innerHTML = names.length
      ? names
          .map((n) => `<option value="${escapeHtml(n)}"${n === current ? " selected" : ""}>${escapeHtml(n)}</option>`)
          .join("")
      : `<option value="">모델 없음</option>`;
    select.disabled = !names.length;
  } catch (err) {
    bar.classList.remove("ok");
    bar.classList.add("off");
    status.textContent = "올라마 상태를 읽지 못했어요: " + err.message;
  }
}

/* ------------------------------------------------ ✍️ 가르치기 */
function renderTaught(taught) {
  const box = $("teach-info");
  if (!box || !taught) return;
  if (!taught.chars) {
    box.textContent = "아직 가르친 말이 없어요. 한 줄이라도 적어 보세요.";
    return;
  }
  box.innerHTML =
    `가르친 말 <b>${fmt(taught.lines)}</b>줄 · ${fmt(taught.chars)}자 → 학습 데이터 ${fmt(taught.dataset_chars)}자` +
    (taught.recent && taught.recent.length ? `<br><span class="muted">최근: ${escapeHtml(taught.recent[taught.recent.length - 1]).slice(0, 60)}</span>` : "");
}

async function sendTeach(text) {
  const value = (text || "").trim();
  if (!value) {
    toast("가르칠 문장을 적어 주세요");
    return;
  }
  try {
    const res = await api("/api/teach", { method: "POST", body: JSON.stringify({ text: value }) });
    toast(`✍️ ${res.added_lines}줄 가르쳤어요 · 총 ${fmt(res.lines)}줄`);
    $("teach-text").value = "";
    renderTaught(res);
    await loadState();
  } catch (err) {
    toast("가르치기 실패: " + err.message);
  }
}

/* ------------------------------------------------ 📚 내 책장 */
async function loadBooks() {
  const box = $("books-list");
  if (!box) return;
  try {
    const data = await api("/api/books");
    renderBooks(data.items || [], data);
  } catch (err) {
    box.innerHTML = `<div class="none">책장을 읽지 못했어요: ${escapeHtml(err.message)}</div>`;
  }
}

function renderBooks(items, summary) {
  const box = $("books-list");
  if (!box) return;
  if (!items.length) {
    box.innerHTML = `<div class="none">책장이 비었어요. .txt · .md · .pdf 를 올려 보세요.</div>`;
  } else {
    box.innerHTML = items
      .map(
        (b) => `<div class="book">
        <span class="ico">${BOOK_ICON[b.suffix] || "📘"}</span>
        <span class="meta"><b title="${escapeHtml(b.name)}">${escapeHtml(b.name)}</b>
          <span class="${b.error ? "err" : ""}">${b.error ? "읽지 못한 파일" : `${fmt(b.chars)}자 · ${fmt(b.chunks)}구절`} · ${Math.max(1, Math.round(b.bytes / 1024))}KB</span></span>
        <button type="button" data-del="${escapeHtml(b.name)}">지우기</button>
      </div>`
      )
      .join("");
    box.querySelectorAll("[data-del]").forEach((btn) =>
      btn.addEventListener("click", () => deleteBook(btn.getAttribute("data-del")))
    );
  }
  const info = $("books-info");
  if (info && summary) info.textContent = `책 ${fmt(summary.count)}권 · 구절 ${fmt(summary.chunks)}개 · books/ 폴더`;
}

function renderBooksSig(summary) {
  if (!summary) return;
  const sig = (summary.names || []).join("|");
  if (sig === booksSig) return;
  booksSig = sig;
  loadBooks();
}

async function deleteBook(name) {
  if (!confirm(`책장에서 "${name}" 을 지울까요?\n파일이 books/ 폴더에서 삭제돼요.`)) return;
  try {
    await api("/api/books/delete", { method: "POST", body: JSON.stringify({ name }) });
    toast(`🗑️ ${name} 지웠어요`);
    booksSig = "";
    await loadBooks();
  } catch (err) {
    toast("지우지 못했어요: " + err.message);
  }
}

async function uploadBook(file) {
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  toast(`📚 ${file.name} 읽는 중…`);
  try {
    const res = await api("/api/books/upload", { method: "POST", body: form });
    toast(`📚 ${res.book.name} 책장에 넣었어요 (${fmt(res.book.chunks)}구절)`);
    booksSig = "";
    await loadBooks();
  } catch (err) {
    toast("책 올리기 실패: " + err.message);
  }
}

async function searchBooks() {
  const q = $("books-query").value.trim();
  const box = $("books-hits");
  if (!q) {
    box.innerHTML = "";
    return;
  }
  try {
    const data = await api(`/api/books/search?q=${encodeURIComponent(q)}&k=3`);
    const hits = data.hits || [];
    box.innerHTML = hits.length
      ? hits
          .map(
            (h) => `<div class="hit"><b>${escapeHtml(h.book)}</b> · 점수 ${h.score}<br>${escapeHtml(h.text).slice(0, 180)}…</div>`
          )
          .join("")
      : `<div class="muted">책장에서 못 찾았어요. 다른 낱말로 해보세요.</div>`;
  } catch (err) {
    box.innerHTML = `<div class="muted">찾지 못했어요: ${escapeHtml(err.message)}</div>`;
  }
}

function renderState(state) {
  window.__state = state;
  $("stat-steps").textContent = fmt(state.steps);
  $("stat-loss").textContent = state.loss_smooth ? state.loss_smooth.toFixed(3) : "-";
  $("stat-mood").textContent = `${state.mood.emoji} ${state.mood.label}`;
  $("stat-params").textContent = fmt(state.params);
  $("stage-emoji").textContent = state.stage.emoji;
  $("stage-name").textContent = state.stage.name;
  $("stage-desc").textContent = state.stage.desc;
  $("bar-fill").style.width = `${Math.round(state.progress * 100)}%`;
  $("dataset-info").textContent =
    `${state.dataset} · ${fmt(state.dataset_chars)}자 · ${fmt(state.dataset_tokens)}토큰 · ` +
    `어휘 ${state.vocab_size}개 · ${state.n_layer}층/${state.n_embd}차원`;
  renderLadder(state);
  renderInterview(state.milestones);
  renderCharacter();
  renderFriendPills();
  renderInfinite(state);
  renderEndless(state);
  renderTaught(state.taught);
  renderBrain(state.brain || brain);
  renderWebButton(state.web_search);
  updateChatCount(state.chat_count);
  renderBooksSig(state.books);
  if (!friendSync && state.character && ART.SPECIES_ART[state.character] && state.character !== currentSpecies) {
    // 서버(state.json)에 저장된 친구가 있으면 그 친구로 이어서
    currentSpecies = state.character;
    try {
      localStorage.setItem(FRIEND_STORE, currentSpecies);
    } catch (_) {}
    renderCharacter(true);
    renderFriendPills();
  }

  const autoBtn = $("btn-auto");
  autoBtn.textContent = state.auto_train ? "⏸ 자동 학습 정지" : "▶ 자동 학습";
  autoBtn.classList.toggle("stop", state.auto_train);
  autoBtn.classList.toggle("primary", !state.auto_train);

  if (state.last_reply && state.last_reply !== lastReply && !animating) {
    lastReply = state.last_reply;
  }
  if (!animating) {
    const line = state.last_reply
      ? state.last_reply
      : state.mood.line;
    if ($("bubble").textContent !== line) setBubble(line, false);
  }

  if (state.steps !== lastSteps) {
    lastSteps = state.steps;
    drawChart(state);
  }
  renderCheckpoints(state.checkpoints || []);
}

/* ------------------------------------------------------------------ 그래프 */
function drawChart(state) {
  const canvas = $("loss-chart");
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const W = 760;
  const H = 300;
  if (canvas.width !== W * dpr) {
    canvas.width = W * dpr;
    canvas.height = H * dpr;
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);

  const padL = 42;
  const padR = 58;
  const padT = 14;
  const padB = 26;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const yMin = 1.1;
  const yMax = 5.0;
  const X = (step) => padL + (Math.max(step, 0) / Math.max(xMax(), 20)) * plotW;
  const Y = (loss) => padT + ((yMax - Math.min(Math.max(loss, yMin), yMax)) / (yMax - yMin)) * plotH;

  function xMax() {
    return Math.max(state.steps, 100);
  }

  // 단계 띠
  const bands = [
    { min: 4.0, max: 5.0, color: "rgba(215, 38, 61, 0.09)", label: "🥚 알" },
    { min: 3.2, max: 4.0, color: "rgba(201, 162, 39, 0.07)", label: "🪶 옹알이" },
    { min: 2.6, max: 3.2, color: "rgba(201, 162, 39, 0.045)", label: "📜 첫 단어" },
    { min: 2.0, max: 2.6, color: "rgba(127, 185, 162, 0.05)", label: "🗡️ 두 단어" },
    { min: 1.6, max: 2.0, color: "rgba(127, 185, 162, 0.035)", label: "⚔️ 문장" },
    { min: 1.1, max: 1.6, color: "rgba(255, 122, 42, 0.07)", label: "👑 말대꾸" },
  ];
  ctx.font = "11px system-ui, sans-serif";
  bands.forEach((band) => {
    const y1 = Y(band.max);
    const y2 = Y(band.min);
    ctx.fillStyle = band.color;
    ctx.fillRect(padL, y1, plotW, y2 - y1);
    ctx.fillStyle = "#9a937f";
    ctx.fillText(band.label, W - padR + 6, (y1 + y2) / 2 + 4);
  });

  // x축 격자
  const ticks = [0, 100, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000].filter(
    (t) => t <= xMax()
  );
  ctx.strokeStyle = "#232936";
  ctx.fillStyle = "#7d7869";
  ctx.lineWidth = 1;
  ticks.forEach((t) => {
    const x = X(t);
    ctx.beginPath();
    ctx.moveTo(x, padT);
    ctx.lineTo(x, padT + plotH);
    ctx.stroke();
    ctx.fillText(fmt(t), x - 8, H - 8);
  });
  [1.6, 2.0, 2.6, 3.2, 4.0].forEach((v) => {
    const y = Y(v);
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();
    ctx.fillStyle = "#6f6a5e";
    ctx.fillText(v.toFixed(1), 8, y + 4);
  });

  // 마일스톤 표시
  ctx.setLineDash([4, 4]);
  ctx.strokeStyle = "rgba(201, 162, 39, 0.35)";
  state.milestones
    .filter((m) => m.done && m.step > 0)
    .forEach((m) => {
      const x = X(m.step);
      ctx.beginPath();
      ctx.moveTo(x, padT);
      ctx.lineTo(x, padT + plotH);
      ctx.stroke();
    });
  ctx.setLineDash([]);

  // Loss 곡선
  const history = state.history || [];
  if (history.length > 1) {
    ctx.beginPath();
    history.forEach(([step, loss], i) => {
      const x = X(step);
      const y = Y(loss);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "rgba(255, 122, 42, 0.2)";
    ctx.lineWidth = 1;
    ctx.stroke();

    ctx.beginPath();
    history.forEach(([step, , ema], i) => {
      const x = X(step);
      const y = Y(ema);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#e0a35c";
    ctx.lineWidth = 2.4;
    ctx.lineJoin = "round";
    ctx.stroke();

    const last = history[history.length - 1];
    ctx.beginPath();
    ctx.arc(X(last[0]), Y(last[2]), 4, 0, Math.PI * 2);
    ctx.fillStyle = "#e0a35c";
    ctx.fill();
    ctx.fillStyle = "#12151c";
    ctx.beginPath();
    ctx.arc(X(last[0]), Y(last[2]), 1.6, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.fillStyle = "#7d7869";
    ctx.fillText("밥을 주면 곡선이 그려져요", padL + 16, padT + 30);
  }
}

/* ------------------------------------------------------------------ 💬 채팅 */
const MODE_LABEL = { blank: "🥚 백지", smart: "🧠 똑똑이" };

function nowHM() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function messageHtml(entry) {
  const me = entry.role === "user";
  const mode = entry.mode === "smart" ? "smart" : "blank";
  const model = (entry.model || "").replace(/^.*\//, "");
  const badge = mode === "smart" ? `🧠 ${model || "똑똑이"}` : MODE_LABEL.blank;
  const srcs = [];
  const books = [...new Set(entry.sources || [])];
  const webs = [...new Set(entry.web || [])];
  if (books.length) srcs.push(`📖 참고: ${books.join(", ")}`);
  if (webs.length) srcs.push(`🌐 웹 참고: ${webs.join(", ")}`);
  const meta = [me ? "나" : badge, entry.ts || "", entry.elapsed ? `${entry.elapsed}s` : ""]
    .filter(Boolean)
    .join(" · ");
  return `<div class="msg ${me ? "me" : "ai"}${entry.error ? " error" : ""}">
    <div class="bubble-body">${nl2br(entry.text || "")}</div>
    ${srcs.map((line) => `<div class="msg-src">${escapeHtml(line)}</div>`).join("")}
    <div class="msg-meta">${escapeHtml(meta)}</div>
  </div>`;
}

function pushMessage(entry) {
  const log = $("chat-log");
  if (!log) return;
  log.querySelector(".empty")?.remove();
  log.insertAdjacentHTML("beforeend", messageHtml(entry));
  log.scrollTop = log.scrollHeight;
}

function renderChatLog(items) {
  const log = $("chat-log");
  if (!log) return;
  if (!items || !items.length) {
    log.innerHTML = `<div class="empty">아직 대화가 없어요. "안녕?" 이라고 해보세요.</div>`;
    updateChatCount(0);
    return;
  }
  log.innerHTML = items.map(messageHtml).join("");
  log.scrollTop = log.scrollHeight;
  updateChatCount(items.length);
}

function updateChatCount(n) {
  const el = $("chat-count");
  if (el) el.textContent = `대화 ${fmt(n || 0)}개`;
}

async function loadChatHistory() {
  try {
    const data = await api("/api/chat/history?limit=60");
    renderChatLog(data.items || []);
  } catch (err) {
    console.warn("대화 기록을 못 읽었어요", err);
  }
}

function renderWebButton(on) {
  const btn = $("btn-web");
  if (!btn) return;
  btn.classList.toggle("on", !!on);
  btn.setAttribute("aria-pressed", on ? "true" : "false");
  btn.textContent = on ? "🌐 웹 검색 ON" : "🌐 웹 검색";
  btn.disabled = brain !== "smart";
  btn.title =
    brain === "smart"
      ? on
        ? "질문마다 위키백과/웹에서 찾아 함께 참고해요"
        : "켜면 질문을 위키백과/웹에서도 찾아 참고해요"
      : "웹 검색은 똑똑한 모드에서만 써요";
}

async function sendChat(prompt) {
  if (!prompt || animating) return;
  animating = true;
  pushMessage({ role: "user", text: prompt, mode: brain, ts: nowHM() });
  if (brain === "blank") {
    $("jamo-raw").textContent = "";
    $("jamo-text").textContent = "";
  }
  setBubble(brain === "smart" ? "음… 찾아 볼게." : "…", false);
  try {
    const payload = {
      prompt,
      mode: brain,
      temperature: Number($("temp").value),
      max_new_tokens: 34,
      web: $("btn-web").classList.contains("on"),
    };
    if (brain === "smart") payload.model = $("ollama-model").value || "";
    const data = await api("/api/chat", { method: "POST", body: JSON.stringify(payload) });

    if (data.mode === "blank" && data.ok) {
      for (const frame of data.frames || []) {
        if (frame.raw) $("jamo-raw").textContent = frame.raw;
        $("jamo-text").textContent = (frame.text || "").slice(-42);
        await sleep(55);
      }
      $("jamo-raw").textContent = "";
      $("jamo-text").textContent = (data.reply || "").slice(-42);
    }

    const entry =
      (data.entries && data.entries[1]) ||
      {
        role: "assistant",
        text: data.reply || data.error || "",
        mode: data.mode || brain,
        model: data.model,
        ts: nowHM(),
        error: !data.ok,
        sources: (data.sources || []).map((s) => s.book),
        web: (data.web_sources || []).map((w) => w.title),
      };
    pushMessage(entry);
    if (data.ok) {
      lastReply = data.reply || "";
      setBubble((data.reply || "…").slice(0, 90));
    } else {
      setBubble(brain === "smart" ? "올라마를 켜 줘!" : "…", false);
      if (brain === "smart") loadOllama();
    }
    if (data.hint && !data.ok) pushMessage({ role: "assistant", text: `힌트: ${data.hint}`, mode: brain, ts: nowHM(), error: true });
    if (data.web_error) toast("🌐 웹 검색: " + data.web_error);
    await loadState();
  } catch (err) {
    pushMessage({
      role: "assistant",
      text: `대답을 받지 못했어요: ${err.message}`,
      mode: brain,
      ts: nowHM(),
      error: true,
    });
    setBubble("…", false);
  } finally {
    animating = false;
  }
}

/* ------------------------------------------------ 🌐 인터넷 자료 */
function webDocsHtml(docs) {
  return docs
    .map(
      (d) => `<div class="hit"><b>${escapeHtml(d.title)}</b> <span class="muted">${escapeHtml(
        d.source || ""
      )} · ${fmt(d.chars)}자</span><br><span class="muted">${escapeHtml(d.url || "")}</span><br>${escapeHtml(
        d.snippet || ""
      )}</div>`
    )
    .join("");
}

function webTarget() {
  return ($("web-target").value || "").trim();
}

async function previewWeb() {
  const target = webTarget();
  const box = $("web-preview");
  if (!target) {
    toast("키워드나 주소를 넣어 주세요");
    return;
  }
  box.innerHTML = `<div class="muted">가져오는 중…</div>`;
  $("web-info").textContent = "미리보기 중…";
  try {
    const data = await api(`/api/web/preview?q=${encodeURIComponent(target)}&limit=${$("web-limit").value}`);
    box.innerHTML = webDocsHtml(data.documents || []);
    $("web-info").textContent = `${(data.documents || []).length}건 미리보기 — 아래 버튼으로 저장해요`;
  } catch (err) {
    box.innerHTML = "";
    $("web-info").textContent = "가져오지 못했어요: " + err.message;
  }
}

async function learnWeb() {
  const target = webTarget();
  if (!target) {
    toast("키워드나 주소를 넣어 주세요");
    return;
  }
  const body = {
    target,
    to_dataset: $("web-to-dataset").checked,
    to_books: $("web-to-books").checked,
    limit: Number($("web-limit").value),
  };
  if (!body.to_dataset && !body.to_books) {
    toast("학습 데이터와 책장 중 하나는 골라 주세요");
    return;
  }
  $("web-info").textContent = "가져와서 저장하는 중…";
  try {
    const data = await api("/api/web/learn", { method: "POST", body: JSON.stringify(body) });
    const parts = [];
    if (data.books && data.books.length) parts.push(`📚 책장에 ${data.books.map((b) => b.name).join(", ")}`);
    if (data.taught) parts.push(`✍️ 학습 데이터 ${fmt(data.taught.lines)}줄`);
    $("web-preview").innerHTML = webDocsHtml(data.documents || []);
    $("web-info").textContent = `${(data.documents || []).length}건 · ${fmt(data.chars)}자 저장 — ${parts.join(" · ")}`;
    toast("🌐 인터넷 자료 저장 완료");
    booksSig = "";
    await loadBooks();
    await loadState();
  } catch (err) {
    $("web-info").textContent = "저장하지 못했어요: " + err.message;
  }
}

async function loadState() {
  try {
    const state = await api("/api/state");
    renderState(state);
  } catch (err) {
    console.error(err);
  }
}

async function loadDatasets() {
  const data = await api("/api/datasets");
  const select = $("dataset-select");
  select.innerHTML = data.items
    .map(
      (d) =>
        `<option value="${escapeHtml(d.name)}"${d.name === data.current ? " selected" : ""}>${escapeHtml(
          d.name
        )} (${fmt(d.chars)}자)</option>`
    )
    .join("");
}

function setup() {
  document.querySelectorAll(".feed").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const steps = Number(btn.dataset.steps);
      btn.disabled = true;
      try {
        const res = await api("/api/feed", {
          method: "POST",
          body: JSON.stringify({ steps }),
        });
        toast(`🍚 +${steps} 스텝! (대기 ${fmt(res.queued)})`);
      } catch (err) {
        toast("실패: " + err.message);
      } finally {
        setTimeout(() => (btn.disabled = false), 400);
      }
    });
  });

  $("btn-auto").addEventListener("click", async () => {
    const on = !$("btn-auto").classList.contains("stop");
    try {
      const res = await api("/api/auto", { method: "POST", body: JSON.stringify({ on }) });
      toast(res.auto_train ? "▶ 자동 학습 시작" : "⏸ 자동 학습 정지");
      await loadState();
    } catch (err) {
      toast("실패: " + err.message);
    }
  });

  /* ♾️ 무한 학습 */
  $("btn-infinite").addEventListener("click", async () => {
    const btn = $("btn-infinite");
    const on = !btn.classList.contains("on");
    btn.disabled = true;
    try {
      const res = await api("/api/continuous", { method: "POST", body: JSON.stringify({ on }) });
      toast(on ? "♾️ 무한 학습 시작 — 손 안 대도 계속 자라요" : "⏸ 무한 학습 정지 · 체크포인트에 저장했어요");
      if (res.saved) toast(`💾 ${fmt(res.saved.steps)}스텝 저장`);
      await loadState();
    } catch (err) {
      toast("무한 학습 전환 실패: " + err.message);
    } finally {
      btn.disabled = false;
    }
  });

  /* 🧠 두뇌 전환 */
  $("brain-blank").addEventListener("click", () => setBrain("blank"));
  $("brain-smart").addEventListener("click", () => setBrain("smart"));
  $("btn-ollama-refresh").addEventListener("click", () => {
    loadOllama();
    toast("올라마 다시 확인 중…");
  });
  $("ollama-model").addEventListener("change", async (e) => {
    const name = e.target.value;
    try {
      await api("/api/ollama/model", { method: "POST", body: JSON.stringify({ name }) });
      toast(`🧠 모델: ${name}`);
    } catch (err) {
      toast("모델 선택 실패: " + err.message);
    }
  });

  /* ✍️ 가르치기 */
  $("btn-teach").addEventListener("click", () => sendTeach($("teach-text").value));
  $("teach-text").addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") sendTeach($("teach-text").value);
  });
  $("teach-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api("/api/teach/upload", { method: "POST", body: form });
      toast(`✍️ ${res.source} · ${res.added_lines}줄 가르쳤어요`);
      renderTaught(res);
      await loadState();
    } catch (err) {
      toast("가르치기 실패: " + err.message);
    } finally {
      event.target.value = "";
    }
  });

  /* 📚 내 책장 */
  $("book-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    await uploadBook(file);
    event.target.value = "";
  });
  $("btn-books-search").addEventListener("click", searchBooks);
  $("books-query").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      searchBooks();
    }
  });
  $("btn-books").addEventListener("click", () => {
    $("card-books").scrollIntoView({ behavior: "smooth", block: "center" });
    $("books-list").classList.add("flash");
    setTimeout(() => $("books-list").classList.remove("flash"), 900);
  });

  const saveCkpt = async () => {
    try {
      const res = await api("/api/checkpoints/save", {
        method: "POST",
        body: JSON.stringify({ label: "수동 저장" }),
      });
      toast(`💾 저장했어요 · ${fmt(res.steps)}스텝`);
      await loadState();
    } catch (err) {
      toast("저장 실패: " + err.message);
    }
  };
  $("btn-save").addEventListener("click", saveCkpt);
  $("btn-ckpt").addEventListener("click", saveCkpt);

  $("btn-reset").addEventListener("click", async () => {
    if (!confirm("정말 처음부터 다시 키울까요?\n지금의 성장 기록과 인터뷰가 사라져요. (체크포인트 파일은 남아요)")) return;
    try {
      const res = await api("/api/reset", { method: "POST" });
      toast(`🥚 알로 돌아갔어요 (Loss ${res.initial_loss})`);
      lastSteps = -1;
      lastMilestones = "";
      lastReply = "";
      await loadState();
    } catch (err) {
      toast("초기화 실패: " + err.message);
    }
  });

  $("chat-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = $("chat-input");
    const prompt = input.value.trim();
    if (!prompt || animating) return;
    input.value = "";
    await sendChat(prompt);
  });

  /* 🌐 웹 검색 토글 · 🧹 대화 지우기 */
  $("btn-web").addEventListener("click", async () => {
    if (brain !== "smart") {
      toast("웹 검색은 🧠 똑똑한 모드에서만 써요");
      return;
    }
    const on = !$("btn-web").classList.contains("on");
    try {
      const res = await api("/api/web/search", { method: "POST", body: JSON.stringify({ on }) });
      renderWebButton(res.web_search);
      toast(res.web_search ? "🌐 웹 검색 켜짐 — 답할 때 위키백과/웹도 참고해요" : "🌐 웹 검색 꺼짐");
    } catch (err) {
      toast("웹 검색 전환 실패: " + err.message);
    }
  });

  $("btn-chat-clear").addEventListener("click", async () => {
    if (!confirm("대화 기록을 모두 지울까요?\n(되돌릴 수 없어요)")) return;
    try {
      const res = await api("/api/chat/clear", { method: "POST" });
      renderChatLog([]);
      lastReply = "";
      toast(`🧹 대화 ${fmt(res.cleared)}개 지웠어요`);
    } catch (err) {
      toast("지우지 못했어요: " + err.message);
    }
  });

  /* 🌐 인터넷 자료 */
  $("btn-web-preview").addEventListener("click", previewWeb);
  $("btn-web-learn").addEventListener("click", learnWeb);
  $("web-target").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      previewWeb();
    }
  });

  $("temp").addEventListener("input", (e) => {
    $("temp-val").textContent = Number(e.target.value).toFixed(2);
  });

  $("btn-dataset").addEventListener("click", async () => {
    const name = $("dataset-select").value;
    try {
      const res = await api("/api/datasets/select", {
        method: "POST",
        body: JSON.stringify({ name }),
      });
      toast(`📖 ${res.name} 적용 · ${fmt(res.chars)}자 (${fmt(res.tokens)}토큰)`);
      await loadState();
    } catch (err) {
      toast("데이터 적용 실패: " + err.message);
    }
  });

  $("data-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api("/api/datasets/upload", { method: "POST", body: form });
      toast(`📄 ${res.name} 올리고 적용했어요`);
      await loadDatasets();
      await loadState();
    } catch (err) {
      toast("업로드 실패: " + err.message);
    } finally {
      event.target.value = "";
    }
  });

  $("btn-threads").addEventListener("click", async () => {
    const n = Number($("threads").value) || 4;
    try {
      const res = await api("/api/settings", { method: "POST", body: JSON.stringify({ num_threads: n }) });
      toast(`⚙️ CPU 스레드 ${res.num_threads}개`);
    } catch (err) {
      toast("설정 실패: " + err.message);
    }
  });

  $("btn-shorts").addEventListener("click", () => {
    const app = $("app");
    app.classList.toggle("shorts");
    $("btn-shorts").classList.toggle("on", app.classList.contains("shorts"));
    toast(app.classList.contains("shorts") ? "📱 9:16 쇼츠 뷰" : "🖥 기본 뷰");
    setTimeout(() => drawChart(window.__state || { steps: 0, history: [], milestones: [] }), 60);
  });

  $("btn-help").addEventListener("click", () => $("modal").classList.add("show"));
  $("modal").addEventListener("click", (e) => {
    if (e.target.id === "modal" || e.target.classList.contains("close")) {
      $("modal").classList.remove("show");
    }
  });
}

/* ------------------------------------------------------------------ 시작 */
setup();
renderFriendPills();
loadFriends();
loadDatasets();
loadOllama();
loadBooks();
loadChatHistory();
loadState().then(() => {
  if (!window.__state) return;
  $("threads").value = window.__state.num_threads;
  renderBrain(window.__state.brain || "blank");
  if (window.__state.character && ART.SPECIES_ART[window.__state.character]) {
    currentSpecies = window.__state.character;
    renderFriendPills();
    renderCharacter(true);
  }
  if (window.__state.stage.key === "egg") {
    setBubble(window.__state.mood.line, false);
  }
});
setInterval(async () => {
  if (!document.hidden) await loadState();
}, 900);
setInterval(() => {
  fetch("/api/ping", { method: "POST" }).catch(() => {});
}, 2500);
