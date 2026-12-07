/* DK-Tamagotchi-AI v0.2 — 동물의 숲 주민 느낌 캐릭터 그림
 *
 * 종(냥이·몽실·토실·곰돌·개굴) × 단계(알·옹알이·첫 단어·두 단어·문장·말대꾸)를
 * 모두 다른 그림으로 그립니다. 기분에 따라 눈·입·이모션이 바뀝니다.
 *
 * 화면 크기: viewBox 0 0 200 200, 캐릭터는 아래쪽(y≈190)에 발을 딛습니다.
 */
"use strict";

(function () {
const SPECIES_ART = {
  cat: {
    key: "cat",
    name: "냥이",
    kind: "고양이",
    emoji: "🐱",
    tagline: "새침한데 자꾸 애교",
    fur: "#f8d7a4",
    furDark: "#e9bb84",
    furLight: "#ffeccd",
    belly: "#fff8ec",
    inner: "#ffbccb",
    line: "#c99463",
    blush: "#ffadb8",
    nose: "#ef8f95",
    accent: "#ffb3c6",
    accentDark: "#f08ea8",
    headRx: 1,
    headRy: 0.96,
    eyeDx: 0.4,
    eyeDy: 0.06,
    muzzle: 0.66,
    whiskers: true,
    tail: "curl",
    egg: { base: "#ffebcd", dot: "#edbd8a", line: "#dfa771", pattern: "paw" },
  },
  dog: {
    key: "dog",
    name: "몽실",
    kind: "강아지",
    emoji: "🐶",
    tagline: "꼬리 흔들며 반김",
    fur: "#f6e6cf",
    furDark: "#dcb894",
    furLight: "#fff6e6",
    belly: "#fffaf1",
    inner: "#f6c9b4",
    line: "#c8a37c",
    blush: "#ffc0b0",
    nose: "#6d5644",
    accent: "#9fd8c6",
    accentDark: "#6fbfa8",
    headRx: 1.02,
    headRy: 0.98,
    eyeDx: 0.41,
    eyeDy: 0.07,
    muzzle: 0.72,
    tail: "wag",
    egg: { base: "#fff2dc", dot: "#e7c79c", line: "#d9b78c", pattern: "spots" },
  },
  rabbit: {
    key: "rabbit",
    name: "토실",
    kind: "토끼",
    emoji: "🐰",
    tagline: "깡충깡충 당근러버",
    fur: "#fdf7f2",
    furDark: "#efdcd8",
    furLight: "#ffffff",
    belly: "#ffffff",
    inner: "#ffc6d5",
    line: "#d8b8b6",
    blush: "#ffb4c6",
    nose: "#f09bb0",
    accent: "#ffc2d1",
    accentDark: "#f3a3b8",
    headRx: 0.98,
    headRy: 1,
    eyeDx: 0.4,
    eyeDy: 0.07,
    muzzle: 0.64,
    tail: "pom",
    egg: { base: "#fff6f4", dot: "#f7c8d2", line: "#eeb9c6", pattern: "carrot" },
  },
  bear: {
    key: "bear",
    name: "곰돌",
    kind: "아기곰",
    emoji: "🐻",
    tagline: "느긋한 꿀단지",
    fur: "#ecc79c",
    furDark: "#d7a877",
    furLight: "#f9e3c6",
    belly: "#f8e6c8",
    inner: "#f2cfa8",
    line: "#b98c5f",
    blush: "#ffb59c",
    nose: "#7b5a41",
    accent: "#ffd166",
    accentDark: "#e8b33f",
    headRx: 1.05,
    headRy: 0.95,
    eyeDx: 0.4,
    eyeDy: 0.06,
    muzzle: 0.78,
    tail: "nub",
    egg: { base: "#fdf0d9", dot: "#e3bb87", line: "#d3a771", pattern: "honey" },
  },
  frog: {
    key: "frog",
    name: "개굴",
    kind: "개구리",
    emoji: "🐸",
    tagline: "연못의 말랑이",
    fur: "#aae5a0",
    furDark: "#84cd7c",
    furLight: "#c9f2bf",
    belly: "#f7f2b6",
    inner: "#ffd6b8",
    line: "#6faf68",
    blush: "#ffb0a4",
    nose: "#6faf68",
    accent: "#8fd4c1",
    accentDark: "#63b9a3",
    headRx: 1.1,
    headRy: 0.84,
    eyeDx: 0.46,
    eyeDy: -0.12,
    muzzle: 0.9,
    frogEyes: true,
    tail: "none",
    egg: { base: "#e9f8d8", dot: "#a8d894", line: "#93ca7e", pattern: "lily" },
  },
};

const STAGE_KEYS = ["egg", "babble", "first_word", "two_words", "sentence", "talk_back"];

/* 단계마다 머리·몸 크기가 커지고 소품이 하나씩 늘어납니다. */
const LOOK = {
  babble: { r: 29, hx: 100, hy: 108, brx: 24, bry: 20, by: 158, prop: "shell" },
  first_word: { r: 34, hx: 100, hy: 102, brx: 29, bry: 24, by: 158, prop: "scarf" },
  two_words: { r: 37, hx: 100, hy: 98, brx: 32, bry: 27, by: 158, prop: "hat" },
  sentence: { r: 40, hx: 100, hy: 95, brx: 35, bry: 30, by: 159, prop: "book" },
  talk_back: { r: 43, hx: 100, hy: 92, brx: 38, bry: 33, by: 159, prop: "mic" },
};

const MOODS = {
  excited: { eyes: "star", mouth: "open", fx: ["note", "heart", "star"], cls: "excited" },
  eating: { eyes: "happy", mouth: "open", fx: ["note", "spark"], cls: "study" },
  hungry: { eyes: "sad", mouth: "wavy", fx: ["drop", "hungry"], cls: "hungry" },
  calm: { eyes: "normal", mouth: "smile", fx: ["note"], cls: "calm" },
  sleepy: { eyes: "sleep", mouth: "tiny", fx: ["sleep"], cls: "sleepy" },
};

const MOOD_ALIAS = { study: "eating", 공부중: "eating" };

const n1 = (v) => Math.round(v * 10) / 10;
const hex = (c, a) => {
  const v = c.replace("#", "");
  const r = parseInt(v.slice(0, 2), 16);
  const g = parseInt(v.slice(2, 4), 16);
  const b = parseInt(v.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${a})`;
};

/* ------------------------------------------------------------------ 이모션 */
function fxGlyph(kind, x, y, i, color) {
  const cls = `fx fx-${i + 1}`;
  if (kind === "note") {
    return `<g class="${cls}" transform="translate(${n1(x)} ${n1(y)})">
      <path d="M0.6 1 v-14 q7 1.5 8.4 7 q-4.6 -2.6 -8.4 -2.2" fill="${color}" stroke="${color}" stroke-width="1.4" stroke-linejoin="round"/>
      <ellipse cx="-2.2" cy="1.6" rx="4.6" ry="3.6" fill="${color}" transform="rotate(-20 -2.2 1.6)"/>
    </g>`;
  }
  if (kind === "heart") {
    return `<g class="${cls}" transform="translate(${n1(x)} ${n1(y)})">
      <path d="M0 4 C-7 -1 -8 -6 -4 -7.5 C-1.6 -8.4 0 -6.4 0 -5 C0 -6.4 1.6 -8.4 4 -7.5 C8 -6 7 -1 0 4 Z"
        fill="${color}"/>
    </g>`;
  }
  if (kind === "star" || kind === "spark") {
    return `<g class="${cls}" transform="translate(${n1(x)} ${n1(y)})">
      <path d="M0 -6 L1.6 -1.6 L6 0 L1.6 1.6 L0 6 L-1.6 1.6 L-6 0 L-1.6 -1.6 Z" fill="${color}"/>
    </g>`;
  }
  if (kind === "drop") {
    return `<g class="${cls}" transform="translate(${n1(x)} ${n1(y)})">
      <path d="M0 -6 C3.2 -2 5 0.4 5 2.6 A5 5 0 0 1 -5 2.6 C-5 0.4 -3.2 -2 0 -6 Z"
        fill="#8fd0ee" stroke="#6cb8dd" stroke-width="1.2"/>
      <circle cx="-1.6" cy="1.6" r="1.2" fill="#ffffff" opacity="0.8"/>
    </g>`;
  }
  if (kind === "sleep") {
    return `<g class="${cls}" transform="translate(${n1(x)} ${n1(y)})" font-family="system-ui, sans-serif"
      font-weight="800" font-size="13" fill="${color}">Z</g>`;
  }
  if (kind === "hungry") {
    return `<g class="${cls}" transform="translate(${n1(x)} ${n1(y)})">
      <ellipse cx="0" cy="0" rx="4.2" ry="3" fill="#fff6e2" stroke="#e2c08d" stroke-width="1.2"/>
      <path d="M-3 -1 q3 2 6 0" fill="none" stroke="#d9ab73" stroke-width="1.2" stroke-linecap="round"/>
    </g>`;
  }
  return "";
}

function emoteLayer(sp, look, mood) {
  const { hx, hy, r } = look;
  const cfg = MOODS[mood] || MOODS.calm;
  const colors = {
    note: sp.accentDark,
    heart: sp.blush,
    star: "#ffd166",
    spark: "#ffe08a",
    drop: "#8fd0ee",
    sleep: "#b9a9c9",
    hungry: "#e2c08d",
  };
  const spots = [
    [hx + r * 0.8, hy - r * 0.92],
    [hx - r * 0.86, hy - r * 0.5],
    [hx + r * 0.12, hy - r * 1.12],
  ];
  return cfg.fx
    .slice(0, 3)
    .map((kind, i) => {
      const [x, y] = spots[i];
      return fxGlyph(kind, x, y, i, colors[kind] || sp.accent);
    })
    .join("");
}

/* ------------------------------------------------------------------ 얼굴 */
function eyeArt(sp, look, mood) {
  const { hx, hy, r } = look;
  const ex = r * sp.eyeDx;
  const ey = hy + r * sp.eyeDy;
  const rx = r * 0.155;
  const ry = r * 0.2;
  const smile = MOODS[mood] || MOODS.calm;
  const dark = "#3d2f2a";
  const eye = (cx, flip) => {
    const glare = `<ellipse cx="${n1(cx - rx * 0.36)}" cy="${n1(ey - ry * 0.42)}" rx="${n1(rx * 0.5)}" ry="${n1(ry * 0.42)}" fill="#ffffff" opacity="0.95"/>
      <circle cx="${n1(cx + rx * 0.38)}" cy="${n1(ey + ry * 0.38)}" r="${n1(rx * 0.28)}" fill="#ffffff" opacity="0.85"/>`;
    if (sp.frogEyes) {
      // 개굴: 눈알이 머리 위로 툭 튀어나온 동숲 개구리 눈
      const bx = cx;
      const by = ey;
      const br = r * 0.34;
      if (smile.eyes === "happy") {
        return `<g>
          <circle cx="${n1(bx)}" cy="${n1(by + br * 0.15)}" r="${n1(br)}" fill="${sp.furLight}" stroke="${sp.line}" stroke-width="2.2"/>
          <path d="M${n1(bx - br * 0.45)} ${n1(by)} q${n1(br * 0.45)} -${n1(br * 0.55)} ${n1(br * 0.9)} 0"
            fill="none" stroke="${dark}" stroke-width="2.6" stroke-linecap="round"/>
        </g>`;
      }
      if (smile.eyes === "sleep") {
        return `<g>
          <circle cx="${n1(bx)}" cy="${n1(by + br * 0.15)}" r="${n1(br)}" fill="${sp.furLight}" stroke="${sp.line}" stroke-width="2.2"/>
          <path d="M${n1(bx - br * 0.5)} ${n1(by + br * 0.1)} q${n1(br * 0.5)} ${n1(br * 0.45)} ${n1(br)} 0"
            fill="none" stroke="${dark}" stroke-width="2.6" stroke-linecap="round"/>
        </g>`;
      }
      return `<g>
        <circle cx="${n1(bx)}" cy="${n1(by + br * 0.12)}" r="${n1(br)}" fill="${sp.furLight}" stroke="${sp.line}" stroke-width="2.2"/>
        <circle cx="${n1(bx)}" cy="${n1(by + br * 0.18)}" r="${n1(br * 0.5)}" fill="${dark}"/>
        <circle cx="${n1(bx - br * 0.18)}" cy="${n1(by + br * 0.02)}" r="${n1(br * 0.16)}" fill="#fff"/>
        <circle cx="${n1(bx + br * 0.2)}" cy="${n1(by + br * 0.42)}" r="${n1(br * 0.1)}" fill="#fff" opacity="0.85"/>
      </g>`;
    }
    if (smile.eyes === "happy") {
      return `<path d="M${n1(cx - rx * 1.1)} ${n1(ey + ry * 0.12)} q${n1(rx * 1.1)} -${n1(ry * 0.95)} ${n1(rx * 2.2)} 0"
        fill="none" stroke="${dark}" stroke-width="${n1(2.4 + r * 0.02)}" stroke-linecap="round"/>`;
    }
    if (smile.eyes === "sleep") {
      return `<path d="M${n1(cx - rx * 1.05)} ${n1(ey - ry * 0.05)} q${n1(rx * 1.05)} ${n1(ry * 0.5)} ${n1(rx * 2.1)} 0"
        fill="none" stroke="${dark}" stroke-width="${n1(2.2 + r * 0.02)}" stroke-linecap="round"/>`;
    }
    if (smile.eyes === "sad") {
      return `<g>
        <ellipse cx="${n1(cx)}" cy="${n1(ey + ry * 0.12)}" rx="${n1(rx * 0.94)}" ry="${n1(ry * 0.86)}" fill="${dark}"/>
        <path d="M${n1(cx - rx * 1.25)} ${n1(ey - ry * 0.62)} q${n1(rx * 1.2)} -${n1(ry * 0.25)} ${n1(rx * 2.4)} ${n1(ry * 0.1)}"
          fill="none" stroke="${sp.line}" stroke-width="${n1(2 + r * 0.02)}" stroke-linecap="round" opacity="0.75"/>
        ${glare}
      </g>`;
    }
    if (smile.eyes === "star") {
      return `<g>
        <ellipse cx="${n1(cx)}" cy="${n1(ey)}" rx="${n1(rx * 1.02)}" ry="${n1(ry * 1.02)}" fill="${dark}"/>
        <path d="M${n1(cx)} ${n1(ey - ry * 0.72)} L${n1(cx + rx * 0.28)} ${n1(ey - ry * 0.18)}
          L${n1(cx + rx * 0.86)} ${n1(ey)} L${n1(cx + rx * 0.28)} ${n1(ey + ry * 0.18)}
          L${n1(cx)} ${n1(ey + ry * 0.72)} L${n1(cx - rx * 0.28)} ${n1(ey + ry * 0.18)}
          L${n1(cx - rx * 0.86)} ${n1(ey)} L${n1(cx - rx * 0.28)} ${n1(ey - ry * 0.18)} Z"
          fill="#fff8dc"/>
      </g>`;
    }
    return `<g>
      <ellipse cx="${n1(cx)}" cy="${n1(ey)}" rx="${n1(rx)}" ry="${n1(ry)}" fill="${dark}"/>
      ${glare}
    </g>`;
  };
  return eye(hx - ex, -1) + eye(hx + ex, 1);
}

function mouthArt(sp, look, mood) {
  const { hx, hy, r } = look;
  const my = hy + r * 0.42;
  const mode = (MOODS[mood] || MOODS.calm).mouth;
  const dark = "#4b3730";
  const w = Math.max(4.5, r * 0.12);
  if (mode === "open") {
    return `<g>
      <ellipse cx="${n1(hx)}" cy="${n1(my + 1)}" rx="${n1(w * 1.15)}" ry="${n1(w * 0.95)}" fill="#7a4038"/>
      <path d="M${n1(hx - w * 0.6)} ${n1(my + w * 1.25)} q${n1(w * 0.6)} -${n1(w * 0.4)} ${n1(w * 1.2)} 0 Z" fill="#ff9aa8"/>
    </g>`;
  }
  if (mode === "wavy") {
    return `<path d="M${n1(hx - w * 1.2)} ${n1(my)} q${n1(w * 0.6)} -${n1(w * 0.55)} ${n1(w * 1.2)} 0
      q${n1(w * 0.6)} ${n1(w * 0.55)} ${n1(w * 1.2)} 0" fill="none" stroke="${dark}"
      stroke-width="${n1(2 + r * 0.01)}" stroke-linecap="round"/>`;
  }
  if (mode === "tiny") {
    return `<ellipse cx="${n1(hx)}" cy="${n1(my)}" rx="${n1(w * 0.34)}" ry="${n1(w * 0.4)}" fill="${dark}"/>`;
  }
  // 웃는 입 (고양이는 ω, 개구리는 크게)
  if (sp.key === "frog") {
    return `<path d="M${n1(hx - w * 2)} ${n1(my - w * 0.2)} q${n1(w * 2)} ${n1(w * 1.5)} ${n1(w * 4)} 0"
      fill="none" stroke="${dark}" stroke-width="${n1(2.2 + r * 0.01)}" stroke-linecap="round"/>`;
  }
  if (sp.key === "cat") {
    return `<path d="M${n1(hx - w)} ${n1(my - w * 0.1)} q${n1(w * 0.5)} ${n1(w * 0.6)} ${n1(w)} 0
      q${n1(w * 0.5)} ${n1(w * 0.6)} ${n1(w)} 0" fill="none" stroke="${dark}"
      stroke-width="${n1(1.9 + r * 0.01)}" stroke-linecap="round"/>`;
  }
  return `<path d="M${n1(hx - w)} ${n1(my - w * 0.15)} q${n1(w)} ${n1(w * 0.75)} ${n1(w * 2)} 0"
    fill="none" stroke="${dark}" stroke-width="${n1(2 + r * 0.01)}" stroke-linecap="round"/>`;
}

function snoutArt(sp, look) {
  const { hx, hy, r } = look;
  const my = hy + r * 0.42;
  const noseY = hy + r * 0.3;
  if (sp.key === "frog") {
    return `<g>
      <ellipse cx="${n1(hx - r * 0.2)}" cy="${n1(noseY)}" rx="${n1(r * 0.05)}" ry="${n1(r * 0.04)}" fill="${sp.line}"/>
      <ellipse cx="${n1(hx + r * 0.2)}" cy="${n1(noseY)}" rx="${n1(r * 0.05)}" ry="${n1(r * 0.04)}" fill="${sp.line}"/>
    </g>`;
  }
  if (sp.key === "cat") {
    return `<g>
      <path d="M${n1(hx - r * 0.09)} ${n1(noseY + r * 0.03)} q${n1(r * 0.09)} ${n1(r * 0.09)} ${n1(r * 0.18)} 0"
        fill="${sp.nose}" stroke="${hex(sp.nose, 0.9)}" stroke-width="1"/>
      <g stroke="${sp.line}" stroke-width="1.1" stroke-linecap="round" opacity="0.75">
        <path d="M${n1(hx - r * 0.62)} ${n1(my - r * 0.04)} h-${n1(r * 0.24)}"/>
        <path d="M${n1(hx - r * 0.6)} ${n1(my + r * 0.08)} h-${n1(r * 0.2)}"/>
        <path d="M${n1(hx + r * 0.62)} ${n1(my - r * 0.04)} h${n1(r * 0.24)}"/>
        <path d="M${n1(hx + r * 0.6)} ${n1(my + r * 0.08)} h${n1(r * 0.2)}"/>
      </g>
    </g>`;
  }
  if (sp.key === "dog") {
    return `<g>
      <ellipse cx="${n1(hx)}" cy="${n1(hy + r * 0.32)}" rx="${n1(r * 0.36)}" ry="${n1(r * 0.28)}" fill="${sp.furLight}" opacity="0.95"/>
      <ellipse cx="${n1(hx)}" cy="${n1(noseY)}" rx="${n1(r * 0.12)}" ry="${n1(r * 0.085)}" fill="${sp.nose}"/>
      <path d="M${n1(hx - r * 0.04)} ${n1(noseY + r * 0.1)} v${n1(r * 0.1)} h${n1(r * 0.08)}"
        fill="none" stroke="${sp.line}" stroke-width="1.1" stroke-linecap="round"/>
    </g>`;
  }
  if (sp.key === "rabbit") {
    return `<g>
      <path d="M${n1(hx - r * 0.08)} ${n1(noseY)} q${n1(r * 0.08)} -${n1(r * 0.06)} ${n1(r * 0.16)} 0
        q-${n1(r * 0.08)} ${n1(r * 0.11)} -${n1(r * 0.16)} 0 Z" fill="${sp.nose}"/>
    </g>`;
  }
  // 곰
  return `<g>
    <ellipse cx="${n1(hx)}" cy="${n1(hy + r * 0.36)}" rx="${n1(r * 0.42)}" ry="${n1(r * 0.3)}" fill="${sp.furLight}" opacity="0.85"/>
    <ellipse cx="${n1(hx)}" cy="${n1(noseY)}" rx="${n1(r * 0.13)}" ry="${n1(r * 0.1)}" fill="${sp.nose}"/>
    <path d="M${n1(hx - r * 0.05)} ${n1(noseY + r * 0.11)} q${n1(r * 0.05)} ${n1(r * 0.08)} ${n1(r * 0.1)} 0"
      fill="none" stroke="${sp.line}" stroke-width="1" stroke-linecap="round"/>
  </g>`;
}

function blushArt(sp, look) {
  const { hx, hy, r } = look;
  const ex = r * sp.eyeDx;
  const y = hy + r * sp.eyeDy + r * 0.32;
  const rx = r * 0.165;
  const ry = r * 0.1;
  return `<g opacity="0.72">
    <ellipse cx="${n1(hx - ex - r * 0.2)}" cy="${n1(y)}" rx="${n1(rx)}" ry="${n1(ry)}" fill="${sp.blush}"/>
    <ellipse cx="${n1(hx + ex + r * 0.2)}" cy="${n1(y)}" rx="${n1(rx)}" ry="${n1(ry)}" fill="${sp.blush}"/>
  </g>`;
}

/* ------------------------------------------------------------------ 종별 귀/꼬리 */
function earsArt(sp, look) {
  const { hx, hy, r } = look;
  const l = sp.line;
  const sw = n1(2 + r * 0.035);
  switch (sp.key) {
    case "cat":
      return `<g stroke="${l}" stroke-width="${sw}" stroke-linejoin="round">
        <path d="M${n1(hx - r * 0.74)} ${n1(hy - r * 0.6)} L${n1(hx - r * 0.98)} ${n1(hy - r * 1.18)}
          L${n1(hx - r * 0.16)} ${n1(hy - r * 0.86)} Z" fill="${sp.fur}"/>
        <path d="M${n1(hx + r * 0.74)} ${n1(hy - r * 0.6)} L${n1(hx + r * 0.98)} ${n1(hy - r * 1.18)}
          L${n1(hx + r * 0.16)} ${n1(hy - r * 0.86)} Z" fill="${sp.fur}"/>
        <path d="M${n1(hx - r * 0.72)} ${n1(hy - r * 0.68)} L${n1(hx - r * 0.85)} ${n1(hy - r * 1)}
          L${n1(hx - r * 0.34)} ${n1(hy - r * 0.82)} Z" fill="${sp.inner}" stroke="none"/>
        <path d="M${n1(hx + r * 0.72)} ${n1(hy - r * 0.68)} L${n1(hx + r * 0.85)} ${n1(hy - r * 1)}
          L${n1(hx + r * 0.34)} ${n1(hy - r * 0.82)} Z" fill="${sp.inner}" stroke="none"/>
      </g>`;
    case "dog":
      return `<g stroke="${l}" stroke-width="${sw}">
        <ellipse cx="${n1(hx - r * 0.95)}" cy="${n1(hy + r * 0.02)}" rx="${n1(r * 0.24)}" ry="${n1(r * 0.52)}"
          fill="${sp.furDark}" transform="rotate(-14 ${n1(hx - r * 0.95)} ${n1(hy + r * 0.02)})"/>
        <ellipse cx="${n1(hx + r * 0.95)}" cy="${n1(hy + r * 0.02)}" rx="${n1(r * 0.24)}" ry="${n1(r * 0.52)}"
          fill="${sp.furDark}" transform="rotate(14 ${n1(hx + r * 0.95)} ${n1(hy + r * 0.02)})"/>
        <ellipse cx="${n1(hx - r * 0.95)}" cy="${n1(hy + r * 0.08)}" rx="${n1(r * 0.11)}" ry="${n1(r * 0.3)}"
          fill="${sp.inner}" stroke="none" opacity="0.75" transform="rotate(-14 ${n1(hx - r * 0.95)} ${n1(hy + r * 0.08)})"/>
        <ellipse cx="${n1(hx + r * 0.95)}" cy="${n1(hy + r * 0.08)}" rx="${n1(r * 0.11)}" ry="${n1(r * 0.3)}"
          fill="${sp.inner}" stroke="none" opacity="0.75" transform="rotate(14 ${n1(hx + r * 0.95)} ${n1(hy + r * 0.08)})"/>
      </g>`;
    case "rabbit":
      return `<g stroke="${l}" stroke-width="${sw}">
        <ellipse cx="${n1(hx - r * 0.36)}" cy="${n1(hy - r * 1.02)}" rx="${n1(r * 0.19)}" ry="${n1(r * 0.6)}"
          fill="${sp.fur}" transform="rotate(-9 ${n1(hx - r * 0.36)} ${n1(hy - r * 1.02)})"/>
        <ellipse cx="${n1(hx + r * 0.36)}" cy="${n1(hy - r * 1.02)}" rx="${n1(r * 0.19)}" ry="${n1(r * 0.6)}"
          fill="${sp.fur}" transform="rotate(9 ${n1(hx + r * 0.36)} ${n1(hy - r * 1.02)})"/>
        <ellipse cx="${n1(hx - r * 0.36)}" cy="${n1(hy - r * 1.04)}" rx="${n1(r * 0.09)}" ry="${n1(r * 0.42)}"
          fill="${sp.inner}" stroke="none" transform="rotate(-9 ${n1(hx - r * 0.36)} ${n1(hy - r * 1.04)})"/>
        <ellipse cx="${n1(hx + r * 0.36)}" cy="${n1(hy - r * 1.04)}" rx="${n1(r * 0.09)}" ry="${n1(r * 0.42)}"
          fill="${sp.inner}" stroke="none" transform="rotate(9 ${n1(hx + r * 0.36)} ${n1(hy - r * 1.04)})"/>
      </g>`;
    case "bear":
      return `<g stroke="${l}" stroke-width="${sw}">
        <circle cx="${n1(hx - r * 0.72)}" cy="${n1(hy - r * 0.7)}" r="${n1(r * 0.3)}" fill="${sp.fur}"/>
        <circle cx="${n1(hx + r * 0.72)}" cy="${n1(hy - r * 0.7)}" r="${n1(r * 0.3)}" fill="${sp.fur}"/>
        <circle cx="${n1(hx - r * 0.72)}" cy="${n1(hy - r * 0.7)}" r="${n1(r * 0.16)}" fill="${sp.inner}" stroke="none"/>
        <circle cx="${n1(hx + r * 0.72)}" cy="${n1(hy - r * 0.7)}" r="${n1(r * 0.16)}" fill="${sp.inner}" stroke="none"/>
      </g>`;
    default:
      return "";
  }
}

function tailArt(sp, look) {
  const { hx, hy, r, brx, bry, by } = look;
  const l = sp.line;
  const sw = n1(2 + r * 0.03);
  if (sp.tail === "curl") {
    return `<path d="M${n1(hx + brx * 0.86)} ${n1(by + bry * 0.5)}
      q${n1(brx * 0.62)} ${n1(bry * 0.12)} ${n1(brx * 0.5)} -${n1(bry * 0.6)}
      q-${n1(brx * 0.1)} -${n1(bry * 0.62)} -${n1(brx * 0.6)} -${n1(bry * 0.42)}"
      fill="none" stroke="${sp.fur}" stroke-width="${n1(bry * 0.34)}" stroke-linecap="round"/>
      <path d="M${n1(hx + brx * 0.86)} ${n1(by + bry * 0.5)}
      q${n1(brx * 0.62)} ${n1(bry * 0.12)} ${n1(brx * 0.5)} -${n1(bry * 0.6)}
      q-${n1(brx * 0.1)} -${n1(bry * 0.62)} -${n1(brx * 0.6)} -${n1(bry * 0.42)}"
      fill="none" stroke="${l}" stroke-width="${n1(bry * 0.08)}" stroke-linecap="round" opacity="0.35"/>`;
  }
  if (sp.tail === "wag") {
    return `<ellipse cx="${n1(hx + brx * 1.02)}" cy="${n1(by + bry * 0.62)}" rx="${n1(brx * 0.26)}"
      ry="${n1(bry * 0.16)}" fill="${sp.furDark}" stroke="${l}" stroke-width="${sw}"
      transform="rotate(-28 ${n1(hx + brx * 1.02)} ${n1(by + bry * 0.62)})"/>`;
  }
  if (sp.tail === "pom") {
    return `<circle cx="${n1(hx + brx * 1.0)}" cy="${n1(by + bry * 0.5)}" r="${n1(brx * 0.2)}"
      fill="${sp.furLight}" stroke="${l}" stroke-width="${sw}"/>`;
  }
  if (sp.tail === "nub") {
    return `<circle cx="${n1(hx + brx * 0.98)}" cy="${n1(by + bry * 0.55)}" r="${n1(brx * 0.13)}"
      fill="${sp.furDark}" stroke="${l}" stroke-width="${sw}"/>`;
  }
  return "";
}

/* ------------------------------------------------------------------ 소품 */
function propArt(sp, look, stageKey) {
  const { hx, hy, r, brx, bry, by } = look;
  const prop = (LOOK[stageKey] || {}).prop;
  const dark = (c) => c;
  if (prop === "scarf") {
    const y = hy + r * 0.76;
    return `<g>
      <rect x="${n1(hx - r * 0.58)}" y="${n1(y)}" width="${n1(r * 1.16)}" height="${n1(r * 0.32)}"
        rx="${n1(r * 0.14)}" fill="${sp.accent}" stroke="${sp.accentDark}" stroke-width="2"/>
      <path d="M${n1(hx - r * 0.5)} ${n1(y + r * 0.16)} h${n1(r)}" stroke="#ffffff" stroke-width="1.6"
        stroke-dasharray="4 4" opacity="0.8"/>
      <path d="M${n1(hx + r * 0.3)} ${n1(y + r * 0.24)} q${n1(r * 0.2)} ${n1(r * 0.26)} ${n1(r * 0.05)} ${n1(r * 0.56)}
        l${n1(r * 0.36)} -${n1(r * 0.1)} q${n1(r * 0.02)} -${n1(r * 0.3)} -${n1(r * 0.08)} -${n1(r * 0.48)} Z"
        fill="${sp.accentDark}" opacity="0.95"/>
      <circle cx="${n1(hx + r * 0.3)}" cy="${n1(y + r * 0.16)}" r="${n1(r * 0.1)}" fill="${sp.accentDark}"/>
    </g>`;
  }
  if (prop === "book") {
    const bx = hx;
    const byy = by + bry * 0.18;
    return `<g>
      <path d="M${n1(bx - brx * 0.62)} ${n1(byy - bry * 0.2)} q${n1(brx * 0.34)} -${n1(bry * 0.16)} ${n1(brx * 0.62)} ${n1(bry * 0.04)}
        l0 ${n1(bry * 0.48)} q-${n1(brx * 0.3)} -${n1(bry * 0.16)} -${n1(brx * 0.62)} -${n1(bry * 0.02)} Z"
        fill="#fffaf0" stroke="${sp.line}" stroke-width="1.6"/>
      <path d="M${n1(bx + brx * 0.62)} ${n1(byy - bry * 0.2)} q-${n1(brx * 0.34)} -${n1(bry * 0.16)} -${n1(brx * 0.62)} ${n1(bry * 0.04)}
        l0 ${n1(bry * 0.48)} q${n1(brx * 0.3)} -${n1(bry * 0.16)} ${n1(brx * 0.62)} -${n1(bry * 0.02)} Z"
        fill="#fffdf7" stroke="${sp.line}" stroke-width="1.6"/>
      <path d="M${n1(bx)} ${n1(byy - bry * 0.16)} v${n1(bry * 0.5)}" stroke="${sp.line}" stroke-width="1.4"/>
      <g stroke="${hex(sp.line, 0.45)}" stroke-width="1.1" stroke-linecap="round">
        <path d="M${n1(bx - brx * 0.48)} ${n1(byy + bry * 0.02)} h${n1(brx * 0.3)}"/>
        <path d="M${n1(bx - brx * 0.48)} ${n1(byy + bry * 0.14)} h${n1(brx * 0.24)}"/>
        <path d="M${n1(bx + brx * 0.2)} ${n1(byy + bry * 0.02)} h${n1(brx * 0.3)}"/>
        <path d="M${n1(bx + brx * 0.2)} ${n1(byy + bry * 0.14)} h${n1(brx * 0.22)}"/>
      </g>
      <path d="M${n1(bx - brx * 0.3)} ${n1(byy - bry * 0.12)} l${n1(brx * 0.1)} -${n1(bry * 0.16)}"
        stroke="#e8a93f" stroke-width="2" stroke-linecap="round"/>
    </g>`;
  }
  if (prop === "mic") {
    const mx = hx + brx * 0.66;
    const my = by - bry * 0.22;
    return `<g transform="rotate(18 ${n1(mx)} ${n1(my)})">
      <rect x="${n1(mx - r * 0.07)}" y="${n1(my - r * 0.36)}" width="${n1(r * 0.14)}" height="${n1(r * 0.5)}"
        rx="${n1(r * 0.07)}" fill="${sp.accentDark}" stroke="#4b3730" stroke-width="1.2"/>
      <circle cx="${n1(mx)}" cy="${n1(my - r * 0.44)}" r="${n1(r * 0.17)}" fill="#b8c6d6" stroke="#4b3730" stroke-width="1.4"/>
      <g fill="#8898a8">
        <circle cx="${n1(mx - r * 0.06)}" cy="${n1(my - r * 0.5)}" r="1.2"/>
        <circle cx="${n1(mx + r * 0.04)}" cy="${n1(my - r * 0.5)}" r="1.2"/>
        <circle cx="${n1(mx - r * 0.01)}" cy="${n1(my - r * 0.4)}" r="1.2"/>
      </g>
      <path d="M${n1(mx - r * 0.28)} ${n1(my)} q${n1(r * 0.28)} ${n1(r * 0.12)} ${n1(r * 0.56)} 0"
        fill="none" stroke="#4b3730" stroke-width="1.6" stroke-linecap="round"/>
    </g>`;
  }
  return "";
}

function crownArt(sp, look) {
  const { hx, hy, r } = look;
  const base = hy - r * 0.8;
  return `<g>
    <path d="M${n1(hx - r * 0.56)} ${n1(base)} L${n1(hx - r * 0.47)} ${n1(base - r * 0.34)}
      L${n1(hx - r * 0.24)} ${n1(base - r * 0.12)} L${n1(hx)} ${n1(base - r * 0.4)}
      L${n1(hx + r * 0.24)} ${n1(base - r * 0.12)} L${n1(hx + r * 0.47)} ${n1(base - r * 0.34)}
      L${n1(hx + r * 0.56)} ${n1(base)} Z"
      fill="#ffd166" stroke="#e0a93f" stroke-width="1.8" stroke-linejoin="round"/>
    <circle cx="${n1(hx)}" cy="${n1(base - r * 0.08)}" r="${n1(r * 0.07)}" fill="${sp.blush}" stroke="#e0a93f" stroke-width="1"/>
  </g>`;
}

function leafPinArt(sp, look) {
  const { hx, hy, r } = look;
  const x = hx + r * 0.78;
  const y = hy - r * 0.62;
  return `<g transform="translate(${n1(x)} ${n1(y)}) rotate(18)">
    <path d="M0 0 q10 -12 21 -9 q1 12 -16 15 q-4 1 -5 -6 Z" fill="#8ed07d" stroke="#5aa64c" stroke-width="1.6"/>
    <path d="M2 -1 q8 -1 15 -6" fill="none" stroke="#5aa64c" stroke-width="1.2" stroke-linecap="round"/>
  </g>`;
}


/* 머리에 얹는 소품은 얼굴 위에 그려야 보입니다. */
function headPropArt(sp, look, stageKey) {
  const { hx, hy, r } = look;
  const prop = (LOOK[stageKey] || {}).prop;
  if (prop === "shell") {
    // 알 껍질 모자: 깨진 알을 머리에 쓰고 있음 (개굴은 눈을 가리지 않게 위로)
    const edge = hy - r * (sp.key === "frog" ? 0.52 : 0.3);
    const w = r * (sp.key === "frog" ? 0.88 : 0.98);
    const z1 = edge + r * 0.16;
    const z2 = edge + r * 0.2;
    const top = edge - r * 0.62;
    return `<g>
      <path d="M${n1(hx - w)} ${n1(edge)}
        A ${n1(w)} ${n1(r * 1.02)} 0 0 1 ${n1(hx + w)} ${n1(edge)}
        L${n1(hx + w * 0.78)} ${n1(z1)} L${n1(hx + w * 0.56)} ${n1(edge)}
        L${n1(hx + w * 0.34)} ${n1(z2)} L${n1(hx + w * 0.1)} ${n1(edge)}
        L${n1(hx - w * 0.14)} ${n1(z2)} L${n1(hx - w * 0.36)} ${n1(edge)}
        L${n1(hx - w * 0.58)} ${n1(z1)} L${n1(hx - w * 0.78)} ${n1(edge)} Z"
        fill="${sp.egg.base}" stroke="${sp.egg.line}" stroke-width="${n1(2 + r * 0.03)}" stroke-linejoin="round"/>
      <circle cx="${n1(hx - w * 0.38)}" cy="${n1(top + r * 0.42)}" r="${n1(r * 0.09)}" fill="${sp.egg.dot}"/>
      <circle cx="${n1(hx + w * 0.2)}" cy="${n1(top + r * 0.3)}" r="${n1(r * 0.065)}" fill="${sp.egg.dot}"/>
      <circle cx="${n1(hx + w * 0.52)}" cy="${n1(top + r * 0.58)}" r="${n1(r * 0.075)}" fill="${sp.egg.dot}"/>
    </g>`;
  }
  if (prop === "hat") {
    if (sp.key === "rabbit") {
      // 토실은 긴 귀 사이에 리본을 묶어요
      const ty = hy - r * 0.86;
      return `<g transform="translate(${n1(hx)} ${n1(ty)})">
        <path d="M0 0 q-${n1(r * 0.34)} -${n1(r * 0.24)} -${n1(r * 0.4)} ${n1(r * 0.02)}
          q0 ${n1(r * 0.2)} ${n1(r * 0.4)} ${n1(r * 0.1)} Z" fill="${sp.accent}" stroke="${sp.accentDark}" stroke-width="1.8"/>
        <path d="M0 0 q${n1(r * 0.34)} -${n1(r * 0.24)} ${n1(r * 0.4)} ${n1(r * 0.02)}
          q0 ${n1(r * 0.2)} -${n1(r * 0.4)} ${n1(r * 0.1)} Z" fill="${sp.accent}" stroke="${sp.accentDark}" stroke-width="1.8"/>
        <circle cx="0" cy="${n1(r * 0.04)}" r="${n1(r * 0.1)}" fill="${sp.accentDark}"/>
      </g>`;
    }
    const base = hy - r * 0.26;
    const w = sp.key === "cat" ? 0.8 : 0.86;
    return `<g>
      <path d="M${n1(hx - r * w)} ${n1(base)}
        A ${n1(r * w)} ${n1(r * 0.98)} 0 0 1 ${n1(hx + r * w)} ${n1(base)} Z"
        fill="${sp.accent}" stroke="${sp.accentDark}" stroke-width="1.8"/>
      <path d="M${n1(hx - r * w * 0.62)} ${n1(base - r * 0.34)} q${n1(r * w * 0.62)} -${n1(r * 0.2)} ${n1(r * w * 1.24)} 0"
        fill="none" stroke="#ffffff" stroke-width="1.6" opacity="0.55"/>
      <rect x="${n1(hx - r * (w + 0.05))}" y="${n1(base - r * 0.1)}" width="${n1(r * (w + 0.05) * 2)}"
        height="${n1(r * 0.2)}" rx="${n1(r * 0.1)}" fill="${sp.accentDark}" opacity="0.5"/>
      <g stroke="#ffffff" stroke-width="1.2" opacity="0.45">
        <path d="M${n1(hx - r * w * 0.5)} ${n1(base - r * 0.1)} v${n1(r * 0.18)}"/>
        <path d="M${n1(hx)} ${n1(base - r * 0.1)} v${n1(r * 0.18)}"/>
        <path d="M${n1(hx + r * w * 0.5)} ${n1(base - r * 0.1)} v${n1(r * 0.18)}"/>
      </g>
      <circle cx="${n1(hx)}" cy="${n1(base - r * 0.92)}" r="${n1(r * 0.15)}" fill="${sp.furLight}"
        stroke="${sp.line}" stroke-width="1.4"/>
    </g>`;
  }
  if (prop === "crown") {
    return crownArt(sp, look);
  }
  if (prop === "leaf") {
    return leafPinArt(sp, look);
  }
  return "";
}

/* ------------------------------------------------------------------ 알 */
function eggSVG(sp, mood = "calm") {
  const e = sp.egg;
  const pattern = () => {
    switch (e.pattern) {
      case "paw":
        return `<g fill="${e.dot}">
          <g transform="translate(82 112)">
            <ellipse cx="0" cy="2" rx="6" ry="5"/>
            <ellipse cx="-7" cy="-5" rx="2.6" ry="3"/>
            <ellipse cx="0" cy="-7" rx="2.6" ry="3.2"/>
            <ellipse cx="7" cy="-5" rx="2.6" ry="3"/>
          </g>
          <g transform="translate(114 138) rotate(18)">
            <ellipse cx="0" cy="2" rx="5" ry="4.2"/>
            <ellipse cx="-6" cy="-4" rx="2.2" ry="2.6"/>
            <ellipse cx="0" cy="-6" rx="2.2" ry="2.8"/>
            <ellipse cx="6" cy="-4" rx="2.2" ry="2.6"/>
          </g>
          <path d="M96 96 q10 -5 19 0" stroke="${e.dot}" stroke-width="2.6" fill="none" stroke-linecap="round"/>
        </g>`;
      case "spots":
        return `<g fill="${e.dot}">
          <ellipse cx="82" cy="106" rx="9" ry="7"/>
          <ellipse cx="116" cy="132" rx="7" ry="9"/>
          <ellipse cx="92" cy="150" rx="5" ry="4"/>
          <ellipse cx="112" cy="96" rx="4" ry="3.4"/>
          <path d="M74 132 q8 5 16 0" fill="none" stroke="${e.dot}" stroke-width="2.4" stroke-linecap="round"/>
        </g>`;
      case "carrot":
        return `<g>
          <g transform="translate(84 112) rotate(-12)">
            <path d="M0 0 q7 10 3 20 q-8 -8 -6 -20 Z" fill="#ffb07a" stroke="#ef955f" stroke-width="1.2"/>
            <path d="M-2 -2 q-6 -6 -1 -9 q5 1 4 8" fill="#8ed07d"/>
          </g>
          <circle cx="118" cy="128" r="3.4" fill="${e.dot}"/>
          <circle cx="106" cy="146" r="2.6" fill="${e.dot}"/>
          <circle cx="92" cy="96" r="2.4" fill="${e.dot}"/>
          <circle cx="122" cy="104" r="2.2" fill="${e.dot}"/>
        </g>`;
      case "honey":
        return `<g fill="${e.dot}" stroke="${e.line}" stroke-width="1">
          <path d="M84 108 l7 -4 7 4 v8 l-7 4 -7 -4 Z"/>
          <path d="M108 124 l7 -4 7 4 v8 l-7 4 -7 -4 Z"/>
          <path d="M92 142 l6 -3.4 6 3.4 v7 l-6 3.4 -6 -3.4 Z"/>
          <circle cx="116" cy="98" r="3"/>
        </g>`;
      default: // lily
        return `<g>
          <circle cx="84" cy="112" r="10" fill="${e.dot}" opacity="0.85"/>
          <path d="M84 112 L93 118 L75 118 Z" fill="${e.base}"/>
          <circle cx="114" cy="138" r="7" fill="${e.dot}" opacity="0.85"/>
          <path d="M114 138 L121 143 L107 143 Z" fill="${e.base}"/>
          <g stroke="${e.dot}" stroke-width="2.2" fill="none" stroke-linecap="round" opacity="0.9">
            <path d="M72 148 q14 6 28 0 q14 -6 28 0"/>
            <path d="M78 158 q12 5 24 0 q12 -5 24 0"/>
          </g>
        </g>`;
    }
  };
  return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-egg mood-calm" role="img"
    aria-label="${sp.name} 알">
    <ellipse cx="100" cy="186" rx="36" ry="7" fill="rgba(110, 92, 68, 0.16)"/>
    <g class="char-rig wobble">
      <path d="M100 62 C128 62 146 94 146 124 C146 156 126 176 100 176
        C74 176 54 156 54 124 C54 94 74 62 100 62 Z"
        fill="${e.base}" stroke="${e.line}" stroke-width="3"/>
      <ellipse cx="82" cy="96" rx="10" ry="15" fill="#ffffff" opacity="0.55" transform="rotate(-18 82 96)"/>
      <circle cx="120" cy="84" r="3.2" fill="#ffffff" opacity="0.7"/>
      ${pattern()}
      <path d="M116 152 l8 6 -5 6 7 5" fill="none" stroke="${e.line}" stroke-width="2.2"
        stroke-linecap="round" stroke-linejoin="round" opacity="0.8"/>
      <path d="M64 160 q7 4 14 1" fill="none" stroke="${e.line}" stroke-width="2" stroke-linecap="round" opacity="0.5"/>
    </g>
    <g class="fx-layer">
      <g class="fx fx-1"><path d="M150 92 L153.4 99.4 L161 103 L153.4 106.6 L150 114 L146.6 106.6 L139 103 L146.6 99.4 Z" fill="#ffd166"/></g>
      <g class="fx fx-2"><circle cx="52" cy="108" r="3.4" fill="#ffffff" opacity="0.95"/></g>
      <g class="fx fx-3"><circle cx="150" cy="138" r="2.6" fill="#ffffff" opacity="0.8"/></g>
      ${emoteLayer(sp, { hx: 100, hy: 116, r: 40 }, mood)}
    </g>
  </svg>`;
}

/* ------------------------------------------------------------------ 캐릭터 */
function charSVG(speciesKey, stageKey, moodKey) {
  const sp = SPECIES_ART[speciesKey] || SPECIES_ART.cat;
  const stage = STAGE_KEYS.includes(stageKey) ? stageKey : "egg";
  let mood = MOOD_ALIAS[moodKey] || moodKey;
  if (!MOODS[mood]) mood = "calm";
  if (stage === "egg") return eggSVG(sp, mood);

  const look = LOOK[stage];
  const { hx, hy, r, brx, bry, by } = look;
  const cfg = MOODS[mood];
  const headRx = r * sp.headRx;
  const headRy = r * sp.headRy;
  const bodyFill = sp.fur;

  const eyes = eyeArt(sp, look, mood);
  const mouth = mouthArt(sp, look, mood);
  const snout = snoutArt(sp, look);
  const blush = blushArt(sp, look);
  const ears = earsArt(sp, look);
  const tail = tailArt(sp, look);
  const prop = propArt(sp, look, stage);
  const tuft = stage === "first_word" || stage === "two_words" || stage === "sentence"
    ? `<path d="M${n1(hx - r * 0.1)} ${n1(hy - r * 0.9)} q${n1(r * 0.02)} -${n1(r * 0.5)} ${n1(r * 0.36)} -${n1(r * 0.46)}
        q-${n1(r * 0.2)} ${n1(r * 0.16)} -${n1(r * 0.16)} ${n1(r * 0.42)}
        q${n1(r * 0.12)} -${n1(r * 0.1)} ${n1(r * 0.24)} -${n1(r * 0.02)}"
        fill="${sp.fur}" stroke="${sp.line}" stroke-width="${n1(1.6 + r * 0.02)}" stroke-linejoin="round"/>`
    : "";
  const headProp =
    stage === "talk_back" ? crownArt(sp, look) :
    stage === "sentence" ? leafPinArt(sp, look) :
    headPropArt(sp, look, stage);

  const feetY = by + bry * 0.82;
  const footDx = brx * 0.44;

  return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-${stage} mood-${cfg.cls}" role="img"
    aria-label="${sp.name} ${stage}">
    <ellipse cx="100" cy="${n1(feetY + 10)}" rx="${n1(brx * 1.02)}" ry="${n1(bry * 0.2)}"
      fill="rgba(110, 92, 68, 0.16)"/>
    <g class="char-rig ${stage === "babble" ? "hop" : "bob"}">
      ${tail}
      <ellipse cx="${n1(hx - footDx)}" cy="${n1(feetY)}" rx="${n1(brx * 0.24)}" ry="${n1(bry * 0.15)}"
        fill="${sp.furDark}" stroke="${sp.line}" stroke-width="1.6"/>
      <ellipse cx="${n1(hx + footDx)}" cy="${n1(feetY)}" rx="${n1(brx * 0.24)}" ry="${n1(bry * 0.15)}"
        fill="${sp.furDark}" stroke="${sp.line}" stroke-width="1.6"/>
      <ellipse cx="${n1(hx)}" cy="${n1(by)}" rx="${n1(brx)}" ry="${n1(bry)}"
        fill="${bodyFill}" stroke="${sp.line}" stroke-width="${n1(2.4 + r * 0.03)}"/>
      <ellipse cx="${n1(hx)}" cy="${n1(by + bry * 0.24)}" rx="${n1(brx * 0.56)}" ry="${n1(bry * 0.54)}"
        fill="${sp.belly}" opacity="0.92"/>
      <ellipse cx="${n1(hx - brx * 0.94)}" cy="${n1(by - bry * 0.06)}" rx="${n1(brx * 0.16)}" ry="${n1(bry * 0.3)}"
        fill="${sp.fur}" stroke="${sp.line}" stroke-width="1.6" transform="rotate(24 ${n1(hx - brx * 0.94)} ${n1(by - bry * 0.06)})"/>
      <ellipse cx="${n1(hx + brx * 0.94)}" cy="${n1(by - bry * 0.06)}" rx="${n1(brx * 0.16)}" ry="${n1(bry * 0.3)}"
        fill="${sp.fur}" stroke="${sp.line}" stroke-width="1.6" transform="rotate(-24 ${n1(hx + brx * 0.94)} ${n1(by - bry * 0.06)})"/>
      ${prop}
      <g class="char-head">
        ${ears}
        <ellipse cx="${n1(hx)}" cy="${n1(hy)}" rx="${n1(headRx)}" ry="${n1(headRy)}"
          fill="${bodyFill}" stroke="${sp.line}" stroke-width="${n1(2.4 + r * 0.035)}"/>
        ${sp.key === "rabbit" ? `<ellipse cx="${n1(hx)}" cy="${n1(hy + r * 0.34)}" rx="${n1(r * 0.36)}" ry="${n1(r * 0.26)}" fill="${sp.furLight}" opacity="0.85"/>` : ""}
        ${sp.key === "cat" ? `<g fill="${sp.furDark}" opacity="0.6">
          <path d="M${n1(hx - r * 0.2)} ${n1(hy - r * 0.92)} q${n1(r * 0.1)} ${n1(r * 0.16)} ${n1(r * 0.2)} 0" stroke="${sp.furDark}" stroke-width="3" fill="none" stroke-linecap="round"/>
          <path d="M${n1(hx + r * 0.08)} ${n1(hy - r * 0.94)} q${n1(r * 0.08)} ${n1(r * 0.14)} ${n1(r * 0.18)} -${n1(r * 0.02)}" stroke="${sp.furDark}" stroke-width="3" fill="none" stroke-linecap="round"/>
        </g>` : ""}
        ${sp.key === "frog" ? `<ellipse cx="${n1(hx)}" cy="${n1(hy + r * 0.44)}" rx="${n1(r * 0.54)}" ry="${n1(r * 0.3)}" fill="${sp.belly}" opacity="0.92"/>` : ""}
        ${snout}
        ${tuft}
        ${eyes}
        ${blush}
        ${mouth}
        ${headProp}
      </g>
    </g>
    <g class="fx-layer">${emoteLayer(sp, look, mood)}</g>
  </svg>`;
}

/* 캐릭터 고르기 pill 에 쓰는 작은 얼굴 */
function miniFace(speciesKey) {
  const sp = SPECIES_ART[speciesKey] || SPECIES_ART.cat;
  const look = { r: 30, hx: 50, hy: 54, brx: 18, bry: 14, by: 96 };
  return `<svg viewBox="2 -6 96 94" class="mini-face" aria-hidden="true">
    ${earsArt(sp, look)}
    <ellipse cx="${look.hx}" cy="${look.hy}" rx="${look.r * sp.headRx}" ry="${look.r * sp.headRy}"
      fill="${sp.fur}" stroke="${sp.line}" stroke-width="2.4"/>
    ${snoutArt(sp, look)}
    ${eyeArt(sp, look, "calm")}
    ${blushArt(sp, look)}
    ${mouthArt(sp, look, "calm")}
  </svg>`;
}

window.DKCharacters = { SPECIES_ART, STAGE_KEYS, charSVG, miniFace };
})();
