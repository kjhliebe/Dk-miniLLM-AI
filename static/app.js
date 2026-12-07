/* DK-Tamagotchi-AI v0.3 — 화면 로직 */
"use strict";

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fmt = (n) => (n === null || n === undefined ? "-" : Number(n).toLocaleString("ko-KR"));

let lastSteps = -1;
let lastMilestones = "";
let lastReply = "";
let animating = false;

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
  const done = milestones.filter((m) => m.answers);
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
  const ticks = [0, 100, 500, 1000, 2000, 5000, 10000, 20000, 50000].filter(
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

/* ------------------------------------------------------------------ 행동 */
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
      $("chat-log").innerHTML = "";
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
    const log = $("chat-log");
    log.querySelector(".empty")?.remove();
    log.insertAdjacentHTML("beforeend", `<div class="row me"><b>나</b> ${escapeHtml(prompt)}</div>`);
    log.scrollTop = log.scrollHeight;

    animating = true;
    $("jamo-raw").textContent = "";
    $("jamo-text").textContent = "";
    try {
      const data = await api("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          prompt,
          max_new_tokens: 34,
          temperature: Number($("temp").value),
        }),
      });
      setBubble("…", false);
      for (const frame of data.frames) {
        if (frame.raw) $("jamo-raw").textContent = frame.raw;
        $("jamo-text").textContent = frame.text.slice(-42);
        await sleep(65);
      }
      const reply = data.reply || "…";
      $("jamo-raw").textContent = "";
      $("jamo-text").textContent = reply.slice(-42);
      setBubble(reply);
      lastReply = reply;
      log.insertAdjacentHTML(
        "beforeend",
        `<div class="row ai"><b>아기 AI</b> ${escapeHtml(reply)}</div>`
      );
      log.scrollTop = log.scrollHeight;
    } catch (err) {
      toast("대답 실패: " + err.message);
    } finally {
      animating = false;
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
loadState().then(() => {
  if (!window.__state) return;
  $("threads").value = window.__state.num_threads;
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
