/* DK-Tamagotchi-AI v0.1 — 화면 로직 */
"use strict";

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fmt = (n) => (n === null || n === undefined ? "-" : Number(n).toLocaleString("ko-KR"));

let lastSteps = -1;
let lastMilestones = "";
let lastReply = "";
let animating = false;

/* ------------------------------------------------------------------ 캐릭터 */
const CHARS = {
  egg: `
  <svg viewBox="0 0 120 120" aria-label="알">
    <g class="char-wobble">
      <ellipse cx="60" cy="70" rx="34" ry="43" fill="#fffaf0" stroke="#e6d2ad" stroke-width="3.2"/>
      <ellipse cx="47" cy="52" rx="9" ry="13" fill="#ffffff" opacity="0.95"/>
      <circle cx="73" cy="57" r="4.2" fill="#f0ddba"/>
      <circle cx="50" cy="80" r="3.2" fill="#f0ddba"/>
      <circle cx="77" cy="88" r="5" fill="#f0ddba"/>
      <circle cx="62" cy="45" r="2.8" fill="#f0ddba"/>
      <circle cx="58" cy="99" r="3.4" fill="#f0ddba"/>
      <path d="M42 40 l9 7 -7 4 8 6" fill="none" stroke="#e6d2ad" stroke-width="2.4"
            stroke-linecap="round" stroke-linejoin="round"/>
      <path class="sparkle" d="M92 34 l3 6 6 3 -6 3 -3 6 -3 -6 -6 -3 6 -3z" fill="#ffd166"/>
    </g>
  </svg>`,
  babble: `
  <svg viewBox="0 0 120 120" aria-label="옹알이">
    <g class="char-bob">
      <path d="M24 88 q0 22 36 22 q36 0 36 -22 l-9 -7 -8 9 -9 -9 -10 9 -10 -9 -9 9 -8 -9 z"
            fill="#fffaf0" stroke="#e6d2ad" stroke-width="3"/>
      <circle cx="60" cy="60" r="25" fill="#ffe57a" stroke="#e6c74b" stroke-width="3"/>
      <path d="M55 35 q5 -9 10 -1" fill="none" stroke="#e6c74b" stroke-width="3" stroke-linecap="round"/>
      <g class="blink" style="transform-origin:60px 57px">
        <circle cx="51" cy="57" r="3.4" fill="#3b302a"/>
        <circle cx="69" cy="57" r="3.4" fill="#3b302a"/>
      </g>
      <ellipse cx="60" cy="66" rx="5.2" ry="3.6" fill="#ff9f68"/>
      <circle cx="44" cy="66" r="3.6" fill="#ffd166" opacity="0.7"/>
      <circle cx="76" cy="66" r="3.6" fill="#ffd166" opacity="0.7"/>
    </g>
  </svg>`,
  first_word: `
  <svg viewBox="0 0 120 120" aria-label="첫 단어">
    <g class="char-swing">
      <circle cx="34" cy="82" r="13" fill="#8fd694" stroke="#4ea55f" stroke-width="2.8"/>
      <circle cx="54" cy="86" r="14" fill="#a6e2a9" stroke="#4ea55f" stroke-width="2.8"/>
      <circle cx="76" cy="80" r="15" fill="#8fd694" stroke="#4ea55f" stroke-width="2.8"/>
      <circle cx="72" cy="52" r="18" fill="#a6e2a9" stroke="#4ea55f" stroke-width="3"/>
      <g class="blink" style="transform-origin:72px 50px">
        <circle cx="65" cy="50" r="3" fill="#2f3a2c"/>
        <circle cx="79" cy="50" r="3" fill="#2f3a2c"/>
      </g>
      <path d="M67 59 q5 4.5 11 0" fill="none" stroke="#4ea55f" stroke-width="2.2" stroke-linecap="round"/>
      <path d="M66 37 l-5 -10 M79 36 l5 -11" fill="none" stroke="#4ea55f" stroke-width="2.6" stroke-linecap="round"/>
      <circle cx="60" cy="25" r="3.2" fill="#ff9f68"/>
      <circle cx="85" cy="23" r="3.2" fill="#ff9f68"/>
      <circle cx="44" cy="80" r="3.6" fill="#ffffff" opacity="0.55"/>
      <circle cx="64" cy="90" r="3.6" fill="#ffffff" opacity="0.55"/>
    </g>
  </svg>`,
  two_words: `
  <svg viewBox="0 0 120 120" aria-label="두 단어">
    <g class="char-hop">
      <ellipse cx="60" cy="70" rx="29" ry="28" fill="#ffe57a" stroke="#e6c74b" stroke-width="3"/>
      <path d="M33 62 q-9 10 1 18 q4 -6 2 -18z" fill="#ffd166" stroke="#e6c74b" stroke-width="2.4"/>
      <path d="M87 62 q9 10 -1 18 q-4 -6 -2 -18z" fill="#ffd166" stroke="#e6c74b" stroke-width="2.4"/>
      <path d="M53 38 q4 -9 8 -7 q3 -8 8 1 q5 -3 4 7z" fill="#ffe57a" stroke="#e6c74b" stroke-width="2.6"/>
      <g class="blink" style="transform-origin:60px 66px">
        <circle cx="51" cy="66" r="3.2" fill="#3b302a"/>
        <circle cx="70" cy="66" r="3.2" fill="#3b302a"/>
      </g>
      <path d="M56 74 l5 5 5 -5z" fill="#ff9f68"/>
      <path d="M52 98 l-6 8 M70 98 l6 8" fill="none" stroke="#e6a94b" stroke-width="3" stroke-linecap="round"/>
      <circle cx="44" cy="74" r="4" fill="#ffb3c6" opacity="0.7"/>
      <circle cx="78" cy="74" r="4" fill="#ffb3c6" opacity="0.7"/>
    </g>
  </svg>`,
  sentence: `
  <svg viewBox="0 0 120 120" aria-label="문장">
    <g class="char-bob">
      <ellipse cx="60" cy="72" rx="28" ry="27" fill="#fff6e0" stroke="#e0cba6" stroke-width="3"/>
      <path d="M40 40 q0 -12 8 -12 q-1 -10 8 -8 q2 -9 10 -2 q8 -4 8 8 q7 2 3 14z"
            fill="#ff8a7a" stroke="#e0695a" stroke-width="2.4"/>
      <circle cx="60" cy="56" r="20" fill="#fff6e0" stroke="#e0cba6" stroke-width="2.6"/>
      <g class="blink" style="transform-origin:60px 54px">
        <circle cx="53" cy="54" r="3" fill="#3b302a"/>
        <circle cx="68" cy="54" r="3" fill="#3b302a"/>
      </g>
      <path d="M56 62 l4 6 5 -6z" fill="#ffb340"/>
      <circle cx="48" cy="63" r="3.4" fill="#ff8a7a" opacity="0.45"/>
      <path d="M78 64 q10 6 2 16 q-6 -2 -8 -8z" fill="#f3e3c6" stroke="#e0cba6" stroke-width="2.2"/>
      <path d="M50 98 l-5 7 M70 98 l5 7" fill="none" stroke="#e0a94b" stroke-width="3" stroke-linecap="round"/>
    </g>
  </svg>`,
  talk_back: `
  <svg viewBox="0 0 120 120" aria-label="말대꾸">
    <g class="char-bob">
      <path d="M32 96 q-12 4 -14 -6 q-2 -8 8 -8" fill="#8fd694" stroke="#4ea55f" stroke-width="2.6"/>
      <ellipse cx="62" cy="74" rx="30" ry="25" fill="#8fd694" stroke="#4ea55f" stroke-width="3"/>
      <path d="M62 49 q8 -2 14 2 l-6 -12 q-6 -4 -8 10z" fill="#6cc177" stroke="#4ea55f" stroke-width="2.4"/>
      <circle cx="66" cy="52" r="20" fill="#a6e2a9" stroke="#4ea55f" stroke-width="3"/>
      <path d="M50 34 l3 -9 6 7 M66 32 l4 -10 5 9 M80 36 l7 -7 1 10" fill="#6cc177" stroke="#4ea55f" stroke-width="2.2"/>
      <g class="blink" style="transform-origin:66px 50px">
        <circle cx="59" cy="50" r="3.2" fill="#22331f"/>
        <circle cx="74" cy="50" r="3.2" fill="#22331f"/>
      </g>
      <path d="M56 59 q10 8 19 0" fill="none" stroke="#3d8a4b" stroke-width="2.6" stroke-linecap="round"/>
      <circle cx="50" cy="58" r="3" fill="#ffb3c6" opacity="0.6"/>
      <circle cx="82" cy="58" r="3" fill="#ffb3c6" opacity="0.6"/>
      <path d="M52 97 l-6 8 M74 97 l6 8" fill="none" stroke="#4ea55f" stroke-width="3" stroke-linecap="round"/>
    </g>
  </svg>`,
};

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

  const charWrap = $("char-wrap");
  if (charWrap.dataset.stage !== state.stage.key) {
    charWrap.dataset.stage = state.stage.key;
    charWrap.innerHTML = CHARS[state.stage.key] || CHARS.egg;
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
    { min: 4.0, max: 5.0, color: "#fff6e6", label: "🥚 알" },
    { min: 3.2, max: 4.0, color: "#fff1df", label: "🐣 옹알이" },
    { min: 2.6, max: 3.2, color: "#fdf7e3", label: "🐛 첫 단어" },
    { min: 2.0, max: 2.6, color: "#effaf1", label: "🐥 두 단어" },
    { min: 1.6, max: 2.0, color: "#e9f8f5", label: "🐔 문장" },
    { min: 1.1, max: 1.6, color: "#fdeef4", label: "🦖 말대꾸" },
  ];
  ctx.font = "11px system-ui, sans-serif";
  bands.forEach((band) => {
    const y1 = Y(band.max);
    const y2 = Y(band.min);
    ctx.fillStyle = band.color;
    ctx.fillRect(padL, y1, plotW, y2 - y1);
    ctx.fillStyle = "#a08d7b";
    ctx.fillText(band.label, W - padR + 6, (y1 + y2) / 2 + 4);
  });

  // x축 격자
  const ticks = [0, 100, 500, 1000, 2000, 5000, 10000, 20000, 50000].filter(
    (t) => t <= xMax()
  );
  ctx.strokeStyle = "#f1e6d8";
  ctx.fillStyle = "#a08d7b";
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
    ctx.fillStyle = "#b8a695";
    ctx.fillText(v.toFixed(1), 8, y + 4);
  });

  // 마일스톤 표시
  ctx.setLineDash([4, 4]);
  ctx.strokeStyle = "#ffcfa8";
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
    ctx.strokeStyle = "rgba(240, 124, 60, 0.22)";
    ctx.lineWidth = 1;
    ctx.stroke();

    ctx.beginPath();
    history.forEach(([step, , ema], i) => {
      const x = X(step);
      const y = Y(ema);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#f07c3c";
    ctx.lineWidth = 2.4;
    ctx.lineJoin = "round";
    ctx.stroke();

    const last = history[history.length - 1];
    ctx.beginPath();
    ctx.arc(X(last[0]), Y(last[2]), 4, 0, Math.PI * 2);
    ctx.fillStyle = "#f07c3c";
    ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.arc(X(last[0]), Y(last[2]), 1.6, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.fillStyle = "#b8a695";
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
loadDatasets();
loadState().then(() => {
  if (window.__state) $("threads").value = window.__state.num_threads;
});
setInterval(async () => {
  if (!document.hidden) await loadState();
}, 900);
