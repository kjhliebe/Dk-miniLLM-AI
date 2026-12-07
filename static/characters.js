/* DK-Tamagotchi-AI v0.3 — 캐릭터 그림 (3종 × 6단계)
 *
 *  gwangma    : 흑색 도포의 광마/천마 (무협) — 붉은 안광, 흐르는 흑발, 검기
 *  red_dragon : 붉은 비늘의 드래곤 — 뿔, 날개, 화염, 금화 더미
 *  cat        : 저녁 정원의 고양이 — 살구빛 털, 호박빛 눈
 *
 * 모든 그림은 viewBox 0 0 200 200 위에 코드로 그립니다. 발은 y≈186 에 딛습니다.
 * 기분(배고파·신남·공부 중·평온·졸려)에 따라 눈·입·이모션이 바뀝니다.
 */
"use strict";

(function () {
const STAGE_KEYS = ["egg", "babble", "first_word", "two_words", "sentence", "talk_back"];

const THEMES = {
  wuxia: { key: "wuxia", label: "중원 달밤", emoji: "🌕" },
  lair: { key: "lair", label: "용암 레어", emoji: "🌋" },
  garden: { key: "garden", label: "평화로운 정원", emoji: "🌿" },
};

const SPECIES_ART = {
  gwangma: {
    key: "gwangma",
    name: "광마",
    kind: "무협 · 천마",
    emoji: "🗡️",
    tagline: "붉은 안광, 광기의 미소",
    theme: "wuxia",
    accent: "#e63946",
    accent2: "#e8c66a",
    fur: "#1d1b24",
    line: "#0c0b10",
    skin: "#efdcc6",
  },
  red_dragon: {
    key: "red_dragon",
    name: "레드 드래곤",
    kind: "용 · 화염",
    emoji: "🐉",
    tagline: "용암 레어의 작은 주인",
    theme: "lair",
    accent: "#ff5b2e",
    accent2: "#ffc857",
    fur: "#b3261e",
    line: "#4a0d0a",
    skin: "#e8b25c",
  },
  cat: {
    key: "cat",
    name: "냥이",
    kind: "고양이",
    emoji: "🐱",
    tagline: "새침한데 자꾸 애교",
    theme: "garden",
    accent: "#e0a35c",
    accent2: "#f2d18a",
    fur: "#efc894",
    furDark: "#d9a86e",
    furLight: "#ffe9c8",
    belly: "#fff4e2",
    inner: "#e8a894",
    line: "#a9764a",
    nose: "#d97f7f",
    blush: "#f0a091",
  },
};

/* 기분별 표정·이모션 */
const MOODS = {
  excited: { eyes: "glow", mouth: "open", fx: ["ember", "spark", "qi"], cls: "excited" },
  eating: { eyes: "focus", mouth: "open", fx: ["spark", "qi"], cls: "study" },
  hungry: { eyes: "sad", mouth: "wavy", fx: ["drop", "smoke"], cls: "hungry" },
  calm: { eyes: "normal", mouth: "smile", fx: ["spark"], cls: "calm" },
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
let _seq = 0;
const uid = () => `dk${++_seq}`;

/* ------------------------------------------------------------------ 이모션 */
function fxGlyph(kind, x, y, i, color, color2) {
  const cls = `fx fx-${i + 1}`;
  const t = `translate(${n1(x)} ${n1(y)})`;
  if (kind === "spark") {
    return `<g class="${cls}" transform="${t}">
      <path d="M0 -6 L1.4 -1.4 L6 0 L1.4 1.4 L0 6 L-1.4 1.4 L-6 0 L-1.4 -1.4 Z" fill="${color}"/></g>`;
  }
  if (kind === "ember") {
    return `<g class="${cls}" transform="${t}">
      <path d="M0 5 C-4.2 0.4 -2.6 -4 -0.4 -7 C0.4 -3.4 4.6 -1.6 3.4 2.4 C3 4 1.8 5 0 5 Z" fill="${color}"/>
      <path d="M0 4 C-1.8 1 -0.8 -1.4 0 -2.6 C0.6 -0.6 2 0.8 1.4 2.6 Z" fill="${color2 || "#ffd98a"}"/></g>`;
  }
  if (kind === "qi") {
    return `<g class="${cls}" transform="${t}">
      <path d="M-8 4 Q-1 -8 8 -3" fill="none" stroke="${color}" stroke-width="2.4" stroke-linecap="round" opacity="0.9"/>
      <path d="M-5 8 Q2 -1 9 3" fill="none" stroke="${color}" stroke-width="1.3" stroke-linecap="round" opacity="0.65"/></g>`;
  }
  if (kind === "smoke") {
    return `<g class="${cls}" transform="${t}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" opacity="0.7">
      <path d="M0 4 q-4 -4 0 -8 q4 -4 0 -8"/></g>`;
  }
  if (kind === "drop") {
    return `<g class="${cls}" transform="${t}">
      <path d="M0 -6 C3 -2 4.6 0.2 4.6 2.2 A4.6 4.6 0 0 1 -4.6 2.2 C-4.6 0.2 -3 -2 0 -6 Z" fill="#7fb8d8"/>
      <circle cx="-1.4" cy="1.4" r="1.1" fill="#ffffff" opacity="0.8"/></g>`;
  }
  if (kind === "sleep") {
    return `<g class="${cls}" transform="${t}" font-family="system-ui, sans-serif" font-weight="800"
      font-size="12" fill="${color}">Z</g>`;
  }
  return "";
}

function emoteLayer(sp, look, mood) {
  const cfg = MOODS[mood] || MOODS.calm;
  const { hx, hy, r } = look;
  const colors = {
    ember: sp.accent,
    spark: sp.accent2 || "#ffd166",
    qi: sp.accent,
    drop: "#7fb8d8",
    smoke: "#8a8f9c",
    sleep: "#9aa1b0",
  };
  const spots = [
    [hx + r * 0.94, hy - r * 0.86],
    [hx - r * 0.98, hy - r * 0.42],
    [hx + r * 0.22, hy - r * 1.16],
  ];
  return cfg.fx
    .slice(0, 3)
    .map((kind, i) => {
      const [x, y] = spots[i];
      return fxGlyph(kind, x, y, i, colors[kind] || sp.accent, sp.accent2);
    })
    .join("");
}

/* ================================================================== 사람 (광마) */
const HUMAN = {
  babble: { hr: 22, hy: 108, sw: 14, robe: 24, hair: "short", weapon: "wood" },
  first_word: { hr: 24, hy: 100, sw: 17, robe: 29, hair: "tail", weapon: "wood" },
  two_words: { hr: 26, hy: 92, sw: 20, robe: 34, hair: "long", robeTone: "black", grin: true },
  sentence: { hr: 27, hy: 86, sw: 22, robe: 38, hair: "flow", weapon: "sword", grin: true, aura: 1 },
  talk_back: { hr: 29, hy: 80, sw: 25, robe: 42, hair: "flow", weapon: "sword", grin: true, aura: 2, gourd: true, cloak: true },
};

const INK = "#121019";

/* 뒤로 흐르는 머리 — 얼굴 뒤에 깔린다 */
function humanHairBack(sp, L) {
  const { hx, hy, hr, hair } = L;
  if (hair === "short") {
    return `<path d="M${n1(hx - hr * 1.04)} ${n1(hy + hr * 0.1)}
      Q${n1(hx - hr * 1.22)} ${n1(hy - hr * 1.24)} ${n1(hx)} ${n1(hy - hr * 1.28)}
      Q${n1(hx + hr * 1.22)} ${n1(hy - hr * 1.24)} ${n1(hx + hr * 1.04)} ${n1(hy + hr * 0.1)}
      Q${n1(hx + hr * 0.7)} ${n1(hy - hr * 0.3)} ${n1(hx)} ${n1(hy - hr * 0.34)}
      Q${n1(hx - hr * 0.7)} ${n1(hy - hr * 0.3)} ${n1(hx - hr * 1.04)} ${n1(hy + hr * 0.1)} Z"
      fill="${INK}"/>`;
  }
  const len = hair === "tail" ? hr * 2.2 : hr * 3.2;
  const wide = hair === "flow" ? hr * 0.52 : hr * 0.4;
  const strand = (side) => {
    const x0 = hx + side * hr * 0.9;
    const x1 = hx + side * hr * (0.78 + wide / hr * 0.4);
    const xt = hx + side * hr * 1.0;
    const wave = hair === "flow"
      ? `C${n1(x0 + side * wide)} ${n1(hy + len * 0.55)} ${n1(xt + side * wide * 1.6)} ${n1(hy + len * 0.78)} ${n1(xt)} ${n1(hy + len)}
         Q${n1(xt - side * hr * 0.2)} ${n1(hy + len * 0.8)} ${n1(x1)} ${n1(hy + len * 0.62)}`
      : `C${n1(x0 + side * wide)} ${n1(hy + len * 0.5)} ${n1(x1 + side * wide * 0.6)} ${n1(hy + len * 0.8)} ${n1(xt - side * hr * 0.1)} ${n1(hy + len)}
         Q${n1(x1)} ${n1(hy + len * 0.7)} ${n1(x1)} ${n1(hy + len * 0.5)}`;
    return `<path d="M${n1(x0)} ${n1(hy - hr * 0.1)} ${wave}
      Q${n1(x1 - side * hr * 0.1)} ${n1(hy + hr * 0.9)} ${n1(x0)} ${n1(hy - hr * 0.1)} Z" fill="${INK}"/>`;
  };
  const tail = hair === "tail"
    ? `<path d="M${n1(hx + hr * 0.1)} ${n1(hy - hr * 0.9)} C${n1(hx + hr * 1.3)} ${n1(hy - hr * 0.6)} ${n1(hx + hr * 1.5)} ${n1(hy + hr * 0.9)} ${n1(hx + hr * 1.12)} ${n1(hy + hr * 2.3)}
       Q${n1(hx + hr * 0.9)} ${n1(hy + hr * 1.2)} ${n1(hx + hr * 0.5)} ${n1(hy + hr * 0.4)} Z" fill="${INK}"/>`
    : "";
  return `<g>
    <path d="M${n1(hx - hr * 1.02)} ${n1(hy + hr * 0.15)}
      Q${n1(hx - hr * 1.26)} ${n1(hy - hr * 1.26)} ${n1(hx)} ${n1(hy - hr * 1.3)}
      Q${n1(hx + hr * 1.26)} ${n1(hy - hr * 1.26)} ${n1(hx + hr * 1.02)} ${n1(hy + hr * 0.15)}
      Q${n1(hx + hr * 0.72)} ${n1(hy - hr * 0.32)} ${n1(hx)} ${n1(hy - hr * 0.36)}
      Q${n1(hx - hr * 0.72)} ${n1(hy - hr * 0.32)} ${n1(hx - hr * 1.02)} ${n1(hy + hr * 0.15)} Z"
      fill="${INK}"/>
    ${strand(-1)}${strand(1)}${tail}
  </g>`;
}

/* 도포 · 소매 · 허리띠 */
function humanRobe(sp, L) {
  const { hx, hy, hr, sw, robe } = L;
  const sy = hy + hr * 0.98;
  const waist = sy + (186 - sy) * 0.42;
  const tone = L.robeTone === "black" ? ["#232030", "#0f0d15", "#37324a"] : ["#3f3c4c", "#2a2835", "#55516a"];
  return `<g>
    <path d="M${n1(hx - sw)} ${n1(sy)}
      C${n1(hx - sw - 2)} ${n1(sy + 12)} ${n1(hx - sw * 1.12)} ${n1(waist - 6)} ${n1(hx - sw * 1.06)} ${n1(waist + 2)}
      C${n1(hx - robe * 0.82)} ${n1(waist + 26)} ${n1(hx - robe)} ${n1(178)} ${n1(hx - robe * 0.96)} ${n1(185)}
      Q${n1(hx)} ${n1(190)} ${n1(hx + robe * 0.96)} ${n1(185)}
      C${n1(hx + robe)} ${n1(178)} ${n1(hx + robe * 0.82)} ${n1(waist + 26)} ${n1(hx + sw * 1.06)} ${n1(waist + 2)}
      C${n1(hx + sw * 1.12)} ${n1(waist - 6)} ${n1(hx + sw + 2)} ${n1(sy + 12)} ${n1(hx + sw)} ${n1(sy)}
      Q${n1(hx)} ${n1(sy - 7)} ${n1(hx - sw)} ${n1(sy)} Z"
      fill="${tone[0]}" stroke="${tone[1]}" stroke-width="1.8"/>
    <!-- 옷자락 -->
    <path d="M${n1(hx - robe * 0.86)} ${n1(waist + 24)} Q${n1(hx - robe * 0.4)} ${n1(waist + 34)} ${n1(hx)} ${n1(waist + 28)}"
      fill="none" stroke="${tone[2]}" stroke-width="1.3" opacity="0.6"/>
    <path d="M${n1(hx + robe * 0.86)} ${n1(waist + 24)} Q${n1(hx + robe * 0.4)} ${n1(waist + 34)} ${n1(hx)} ${n1(waist + 28)}"
      fill="none" stroke="${tone[2]}" stroke-width="1.3" opacity="0.6"/>
    <!-- 깃 -->
    <path d="M${n1(hx - sw * 0.72)} ${n1(sy - 2)} L${n1(hx - sw * 0.1)} ${n1(sy + hr * 0.9)} L${n1(hx)} ${n1(sy + hr * 0.9)}
      L${n1(hx - sw * 0.2)} ${n1(sy + hr * 0.1)} Z" fill="#332e44" stroke="${hex(sp.accent2, 0.55)}" stroke-width="0.8"/>
    <path d="M${n1(hx + sw * 0.72)} ${n1(sy - 2)} L${n1(hx + sw * 0.1)} ${n1(sy + hr * 0.9)} L${n1(hx)} ${n1(sy + hr * 0.9)}
      L${n1(hx + sw * 0.2)} ${n1(sy + hr * 0.1)} Z" fill="#3d3752" stroke="${hex(sp.accent2, 0.6)}" stroke-width="0.8"/>
    <path d="M${n1(hx - sw * 0.24)} ${n1(sy + hr * 0.12)} L${n1(hx)} ${n1(sy + hr * 0.92)}" stroke="${hex(sp.accent, 0.75)}" stroke-width="1.2"/>
    <!-- 소매 -->
    <path d="M${n1(hx - sw + 1)} ${n1(sy + 1)}
      C${n1(hx - sw - 7)} ${n1(sy + 10)} ${n1(hx - sw - 10)} ${n1(sy + 26)} ${n1(hx - sw - 7)} ${n1(sy + 36)}
      L${n1(hx - sw + 7)} ${n1(sy + 34)}
      C${n1(hx - sw + 6)} ${n1(sy + 20)} ${n1(hx - sw + 6)} ${n1(sy + 8)} ${n1(hx - sw * 0.4)} ${n1(sy + 3)} Z"
      fill="${tone[0]}" stroke="${tone[1]}" stroke-width="1.6"/>
    <path d="M${n1(hx + sw - 1)} ${n1(sy + 1)}
      C${n1(hx + sw + 7)} ${n1(sy + 10)} ${n1(hx + sw + 10)} ${n1(sy + 26)} ${n1(hx + sw + 7)} ${n1(sy + 36)}
      L${n1(hx + sw - 7)} ${n1(sy + 34)}
      C${n1(hx + sw - 6)} ${n1(sy + 20)} ${n1(hx + sw - 6)} ${n1(sy + 8)} ${n1(hx + sw * 0.4)} ${n1(sy + 3)} Z"
      fill="${tone[0]}" stroke="${tone[1]}" stroke-width="1.6"/>
    <path d="M${n1(hx - sw - 7)} ${n1(sy + 35)} q${n1(sw * 0.8)} ${n1(2)} ${n1(sw * 0.9)} 0" stroke="${tone[2]}" stroke-width="1" fill="none"/>
    <path d="M${n1(hx + sw + 7)} ${n1(sy + 35)} q-${n1(sw * 0.8)} ${n1(2)} -${n1(sw * 0.9)} 0" stroke="${tone[2]}" stroke-width="1" fill="none"/>
    <!-- 허리띠 -->
    <path d="M${n1(hx - sw * 1.08)} ${n1(waist - 1)} L${n1(hx + sw * 1.08)} ${n1(waist - 1)}
      L${n1(hx + sw * 1.06)} ${n1(waist + 6)} L${n1(hx - sw * 1.06)} ${n1(waist + 6)} Z" fill="${sp.accent}"/>
    <circle cx="${n1(hx)}" cy="${n1(waist + 2.5)}" r="${n1(hr * 0.12)}" fill="${sp.accent2}"/>
    <path d="M${n1(hx + hr * 0.1)} ${n1(waist + 6)} q${n1(hr * 0.24)} ${n1(hr * 0.5)} ${n1(hr * 0.06)} ${n1(hr * 0.9)}"
      fill="none" stroke="${hex(sp.accent, 0.85)}" stroke-width="2" stroke-linecap="round"/>
    <!-- 손 -->
    <circle cx="${n1(hx - sw - 6)}" cy="${n1(sy + 37)}" r="${n1(hr * 0.17)}" fill="${sp.skin}" stroke="#c9a98c" stroke-width="0.8"/>
    <circle cx="${n1(hx + sw + 6)}" cy="${n1(sy + 37)}" r="${n1(hr * 0.17)}" fill="${sp.skin}" stroke="#c9a98c" stroke-width="0.8"/>
  </g>`;
}

function humanCloak(sp, L) {
  const { hx, hy, hr, robe } = L;
  const sy = hy + hr * 0.98;
  return `<g>
    <path d="M${n1(hx - robe * 1.02)} ${n1(186)}
      C${n1(hx - robe * 1.2)} ${n1(sy + 30)} ${n1(hx - robe * 0.78)} ${n1(sy)} ${n1(hx - hr * 0.3)} ${n1(sy)}
      Q${n1(hx)} ${n1(sy + 8)} ${n1(hx + hr * 0.3)} ${n1(sy)}
      C${n1(hx + robe * 0.78)} ${n1(sy)} ${n1(hx + robe * 1.2)} ${n1(sy + 30)} ${n1(hx + robe * 1.02)} ${n1(186)}
      Q${n1(hx)} ${n1(194)} ${n1(hx - robe * 1.02)} ${n1(186)} Z"
      fill="#0d0b13" stroke="#241f33" stroke-width="1.6"/>
    <path d="M${n1(hx - robe * 0.95)} ${n1(184)} Q${n1(hx)} ${n1(192)} ${n1(hx + robe * 0.95)} ${n1(184)}"
      fill="none" stroke="${hex(sp.accent, 0.5)}" stroke-width="1.2"/>
  </g>`;
}

/* 붉은 검기 */
function humanAura(sp, L, level) {
  if (!level) return "";
  const { hx, hy, hr, robe } = L;
  const cy = hy + hr * 1.5;
  const arcs = level === 1
    ? [[robe + 8, 0.55], [robe + 15, 0.35]]
    : [[robe + 6, 0.7], [robe + 14, 0.5], [robe + 22, 0.32]];
  const ring = (r, o, side, k) => {
    const a0 = side > 0 ? -58 : 122;
    const a1 = side > 0 ? 42 : 238;
    const x1 = hx + side * 4 + r * Math.cos((a0 * Math.PI) / 180) * 0.55;
    const y1 = cy + r * Math.sin((a0 * Math.PI) / 180) * 0.9;
    const x2 = hx + side * 4 + r * Math.cos((a1 * Math.PI) / 180) * 0.55;
    const y2 = cy + r * Math.sin((a1 * Math.PI) / 180) * 0.9;
    return `<path d="M${n1(x1)} ${n1(y1)} A${n1(r * 0.62)} ${n1(r)} 0 0 1 ${n1(x2)} ${n1(y2)}"
      fill="none" stroke="${sp.accent}" stroke-width="${n1(2.6 - k * 0.5)}" opacity="${o}" stroke-linecap="round"/>`;
  };
  return `<g class="char-aura">
    <ellipse cx="${n1(hx)}" cy="${n1(cy)}" rx="${n1(robe * 1.15)}" ry="${n1(hy - 40)}" fill="${hex(sp.accent, 0.08)}"/>
    ${arcs.map(([r, o], k) => ring(r, o, -1, k) + ring(r, o, 1, k)).join("")}
  </g>`;
}

/* 얼굴 밑판 (귀·목·얼굴형) */
function humanHeadBase(sp, L) {
  const { hx, hy, hr } = L;
  const sy = hy + hr * 0.98;
  return `<g>
    <rect x="${n1(hx - hr * 0.2)}" y="${n1(hy + hr * 0.6)}" width="${n1(hr * 0.4)}" height="${n1(hr * 0.5)}"
      rx="${n1(hr * 0.12)}" fill="${sp.skin}" stroke="#c9a98c" stroke-width="0.8"/>
    <ellipse cx="${n1(hx - hr * 0.88)}" cy="${n1(hy + hr * 0.1)}" rx="${n1(hr * 0.14)}" ry="${n1(hr * 0.22)}" fill="${sp.skin}" stroke="#c9a98c" stroke-width="0.7"/>
    <ellipse cx="${n1(hx + hr * 0.88)}" cy="${n1(hy + hr * 0.1)}" rx="${n1(hr * 0.14)}" ry="${n1(hr * 0.22)}" fill="${sp.skin}" stroke="#c9a98c" stroke-width="0.7"/>
    <path d="M${n1(hx - hr * 0.9)} ${n1(hy - hr * 0.2)}
      C${n1(hx - hr * 0.9)} ${n1(hy + hr * 0.7)} ${n1(hx - hr * 0.45)} ${n1(hy + hr * 1.04)} ${n1(hx)} ${n1(hy + hr * 1.04)}
      C${n1(hx + hr * 0.45)} ${n1(hy + hr * 1.04)} ${n1(hx + hr * 0.9)} ${n1(hy + hr * 0.7)} ${n1(hx + hr * 0.9)} ${n1(hy - hr * 0.2)}
      C${n1(hx + hr * 0.9)} ${n1(hy - hr * 1.0)} ${n1(hx - hr * 0.9)} ${n1(hy - hr * 1.0)} ${n1(hx - hr * 0.9)} ${n1(hy - hr * 0.2)} Z"
      fill="${sp.skin}"/>
    <path d="M${n1(hx - hr * 0.62)} ${n1(hy + hr * 0.55)} Q${n1(hx)} ${n1(hy + hr * 1.06)} ${n1(hx + hr * 0.62)} ${n1(hy + hr * 0.55)}
      Q${n1(hx)} ${n1(hy + hr * 0.86)} ${n1(hx - hr * 0.62)} ${n1(hy + hr * 0.55)} Z" fill="${hex("#c9a98c", 0.22)}"/>
  </g>`;
}

/* 눈썹 · 눈 · 입 */
function humanFeatures(sp, L, mood) {
  const { hx, hy, hr } = L;
  const mode = (MOODS[mood] || MOODS.calm).eyes;
  const ex = hr * 0.44;
  const ey = hy + hr * 0.12;
  const er = hr * 0.19;
  const eye = (side) => {
    const cx = hx + ex * side;
    const tilt = side * er * 0.18;
    const glow = `<ellipse cx="${n1(cx)}" cy="${n1(ey)}" rx="${n1(er * 2.1)}" ry="${n1(er * 1.5)}" fill="${hex(sp.accent, mode === "glow" ? 0.4 : 0.2)}"/>`;
    if (mode === "sleep") {
      return `${glow}<path d="M${n1(cx - er)} ${n1(ey)} q${n1(er)} ${n1(er * 0.5)} ${n1(er * 2)} 0"
        fill="none" stroke="#1b1720" stroke-width="1.9" stroke-linecap="round"/>`;
    }
    if (mode === "focus") {
      return `${glow}<path d="M${n1(cx - er * 1.05)} ${n1(ey + er * 0.1)} Q${n1(cx)} ${n1(ey - er * 0.75)} ${n1(cx + er * 1.05)} ${n1(ey + er * 0.1)}"
        fill="none" stroke="#1b1720" stroke-width="2" stroke-linecap="round"/>
        <circle cx="${n1(cx)}" cy="${n1(ey - er * 0.05)}" r="${n1(er * 0.32)}" fill="${sp.accent}"/>`;
    }
    const h = mode === "glow" ? 0.72 : mode === "sad" ? 0.34 : 0.44;
    return `<g>
      ${glow}
      <path d="M${n1(cx - er * 1.2)} ${n1(ey + tilt * 0.4)} Q${n1(cx)} ${n1(ey - er * h)} ${n1(cx + er * 1.2)} ${n1(ey - tilt * 0.4)}
        Q${n1(cx)} ${n1(ey + er * h * 0.9)} ${n1(cx - er * 1.2)} ${n1(ey + tilt * 0.4)} Z"
        fill="#f3e6d4" stroke="#17131c" stroke-width="1.3"/>
      <ellipse cx="${n1(cx)}" cy="${n1(ey + er * 0.02)}" rx="${n1(er * 0.5)}" ry="${n1(er * 0.62)}" fill="${sp.accent}"/>
      <ellipse cx="${n1(cx)}" cy="${n1(ey + er * 0.02)}" rx="${n1(er * 0.16)}" ry="${n1(er * 0.44)}" fill="#1c060b"/>
      <circle cx="${n1(cx - er * 0.18)}" cy="${n1(ey - er * 0.24)}" r="${n1(er * 0.1)}" fill="#fff" opacity="0.9"/>
      <path d="M${n1(cx - er * 1.24)} ${n1(ey - er * (mode === "sad" ? 0.1 : 0.7))} Q${n1(cx)} ${n1(ey - er * (mode === "sad" ? 1.1 : 1.15))} ${n1(cx + er * 1.22)} ${n1(ey - er * 0.72)}"
        fill="none" stroke="#0f0c13" stroke-width="${n1(1.7 + hr * 0.02)}" stroke-linecap="round"/>
      <path d="M${n1(cx - er * 1.5)} ${n1(ey - er * (mode === "sad" ? 0.72 : 1.28))} Q${n1(cx)} ${n1(ey - er * (mode === "sad" ? 1.1 : 1.72))} ${n1(cx + er * 1.42)} ${n1(ey - er * (mode === "sad" ? 0.6 : 1.22))}"
        fill="none" stroke="#0d0a10" stroke-width="${n1(1.8 + hr * 0.03)}" stroke-linecap="round"/>
    </g>`;
  };
  const my = hy + hr * 0.66;
  let mouth;
  if (mode === "sleep") {
    mouth = `<ellipse cx="${n1(hx)}" cy="${n1(my)}" rx="${n1(hr * 0.08)}" ry="${n1(hr * 0.06)}" fill="#5a2028"/>`;
  } else if (mode === "sad") {
    mouth = `<path d="M${n1(hx - hr * 0.26)} ${n1(my)} q${n1(hr * 0.13)} ${n1(hr * 0.1)} ${n1(hr * 0.26)} 0 q${n1(hr * 0.13)} -${n1(hr * 0.1)} ${n1(hr * 0.26)} 0"
      fill="none" stroke="#5a2028" stroke-width="1.7" stroke-linecap="round"/>`;
  } else if (mode === "glow") {
    mouth = `<g>
      <path d="M${n1(hx - hr * 0.34)} ${n1(my - hr * 0.05)} Q${n1(hx + hr * 0.04)} ${n1(my + hr * 0.42)} ${n1(hx + hr * 0.4)} ${n1(my - hr * 0.12)}
        Q${n1(hx + hr * 0.02)} ${n1(my + hr * 0.12)} ${n1(hx - hr * 0.34)} ${n1(my - hr * 0.05)} Z" fill="#430e16"/>
      <path d="M${n1(hx - hr * 0.26)} ${n1(my + hr * 0.02)} Q${n1(hx + hr * 0.04)} ${n1(my + hr * 0.26)} ${n1(hx + hr * 0.3)} ${n1(my - hr * 0.06)}"
        fill="none" stroke="#f3e6d4" stroke-width="1.5"/>
      <path d="M${n1(hx + hr * 0.1)} ${n1(my + hr * 0.03)} l${n1(hr * 0.04)} ${n1(hr * 0.16)} l${n1(hr * 0.06)} -${n1(hr * 0.12)}" fill="#f3e6d4"/>
    </g>`;
  } else if (L.grin) {
    mouth = `<g>
      <path d="M${n1(hx - hr * 0.36)} ${n1(my - hr * 0.02)} Q${n1(hx + hr * 0.04)} ${n1(my + hr * 0.3)} ${n1(hx + hr * 0.42)} ${n1(my - hr * 0.14)}"
        fill="none" stroke="#5a2028" stroke-width="${n1(1.7 + hr * 0.02)}" stroke-linecap="round"/>
      <path d="M${n1(hx + hr * 0.14)} ${n1(my + hr * 0.08)} l${n1(hr * 0.04)} ${n1(hr * 0.14)} l${n1(hr * 0.06)} -${n1(hr * 0.1)}" fill="#f3e6d4"/>
    </g>`;
  } else {
    mouth = `<path d="M${n1(hx - hr * 0.2)} ${n1(my)} Q${n1(hx + hr * 0.04)} ${n1(my + hr * 0.12)} ${n1(hx + hr * 0.24)} ${n1(my - hr * 0.02)}"
      fill="none" stroke="#5a2028" stroke-width="1.6" stroke-linecap="round"/>`;
  }
  return `<g>
    ${eye(-1)}${eye(1)}
    <path d="M${n1(hx)} ${n1(hy + hr * 0.24)} l${n1(-hr * 0.06)} ${n1(hr * 0.12)} l${n1(hr * 0.12)} 0"
      fill="none" stroke="${hex("#b98f70", 0.7)}" stroke-width="1.1" stroke-linejoin="round"/>
    ${mouth}
  </g>`;
}

function humanFace(sp, L, mood) {
  return humanHeadBase(sp, L) + humanFeatures(sp, L, mood);
}

/* 앞머리 · 옆머리 */
function humanHairFront(sp, L, mood) {
  const { hx, hy, hr, hair } = L;
  const fringe = `<path d="M${n1(hx - hr * 0.99)} ${n1(hy - hr * 0.06)}
    C${n1(hx - hr * 1.16)} ${n1(hy - hr * 1.16)} ${n1(hx - hr * 0.72)} ${n1(hy - hr * 1.42)} ${n1(hx)} ${n1(hy - hr * 1.42)}
    C${n1(hx + hr * 0.72)} ${n1(hy - hr * 1.42)} ${n1(hx + hr * 1.16)} ${n1(hy - hr * 1.16)} ${n1(hx + hr * 0.99)} ${n1(hy - hr * 0.06)}
    C${n1(hx + hr * 0.92)} ${n1(hy - hr * 0.48)} ${n1(hx + hr * 0.62)} ${n1(hy - hr * 0.56)} ${n1(hx + hr * 0.34)} ${n1(hy - hr * 0.44)}
    C${n1(hx + hr * 0.12)} ${n1(hy - hr * 0.36)} ${n1(hx - hr * 0.18)} ${n1(hy - hr * 0.52)} ${n1(hx - hr * 0.46)} ${n1(hy - hr * 0.42)}
    C${n1(hx - hr * 0.7)} ${n1(hy - hr * 0.34)} ${n1(hx - hr * 0.93)} ${n1(hy - hr * 0.24)} ${n1(hx - hr * 0.99)} ${n1(hy - hr * 0.06)} Z"
    fill="${INK}"/>`;
  const sidelock = (side) => `<path d="M${n1(hx + side * hr * 0.94)} ${n1(hy - hr * 0.5)}
    C${n1(hx + side * hr * 1.1)} ${n1(hy + hr * 0.3)} ${n1(hx + side * hr * 0.98)} ${n1(hy + hr * 1.1)} ${n1(hx + side * hr * 0.74)} ${n1(hy + hr * 1.7)}
    L${n1(hx + side * hr * 0.56)} ${n1(hy + hr * 1.1)}
    C${n1(hx + side * hr * 0.72)} ${n1(hy + hr * 0.5)} ${n1(hx + side * hr * 0.74)} ${n1(hy + hr * 0.1)} ${n1(hx + side * hr * 0.66)} ${n1(hy - hr * 0.34)} Z" fill="${INK}"/>`;
  return fringe + sidelock(-1) + sidelock(1);
}

function humanWeapon(sp, L) {
  const { hx, hy, hr, sw } = L;
  const handX = hx + sw + 6;
  const handY = hy + hr * 0.98 + 37;
  if (L.weapon === "wood") {
    return `<g transform="rotate(8 ${n1(handX)} ${n1(handY)})">
      <rect x="${n1(handX - 1.8)}" y="${n1(handY - 22)}" width="3.2" height="46" rx="1.6" fill="#a3814f" stroke="#6d5236" stroke-width="0.9"/>
      <rect x="${n1(handX - 3.6)}" y="${n1(handY - 26)}" width="6.8" height="4.4" rx="1.4" fill="#7a5c3c"/>
      <path d="M${n1(handX - 1)} ${n1(handY - 16)} v30" stroke="#c9a874" stroke-width="0.8" opacity="0.5"/>
    </g>`;
  }
  const top = handY - 62;
  return `<g transform="rotate(11 ${n1(handX)} ${n1(handY)})">
    <path d="M${n1(handX)} ${n1(handY + 26)} l-1.4 -8 l2.8 0 Z" fill="#2b2230"/>
    <rect x="${n1(handX - 1.1)}" y="${n1(handY - 12)}" width="2.2" height="40" rx="1" fill="#3a2a3c"/>
    <path d="M${n1(handX)} ${n1(top)} L${n1(handX + 3.2)} ${n1(top + 12)} L${n1(handX + 2.5)} ${n1(handY - 13)} L${n1(handX - 2.5)} ${n1(handY - 13)} L${n1(handX - 3.2)} ${n1(top + 12)} Z"
      fill="#dfe5ee" stroke="#8a94a6" stroke-width="0.9"/>
    <path d="M${n1(handX - 0.5)} ${n1(top + 4)} L${n1(handX - 0.5)} ${n1(handY - 15)}" stroke="#ffffff" stroke-width="0.8" opacity="0.9"/>
    <path d="M${n1(handX - 2)} ${n1(top + 12)} L${n1(handX + 1.8)} ${n1(handY - 16)}" stroke="#9fb0c6" stroke-width="0.6" opacity="0.7"/>
    <rect x="${n1(handX - 7.6)}" y="${n1(handY - 16)}" width="15.2" height="3.8" rx="1.7" fill="${sp.accent2}" stroke="#8a6a22" stroke-width="0.7"/>
    <path d="M${n1(handX + 0.6)} ${n1(handY + 24)} q7 5 3 12" fill="none" stroke="${sp.accent}" stroke-width="2.2" stroke-linecap="round"/>
    ${L.aura ? `<path d="M${n1(handX + 3)} ${n1(top + 6)} Q${n1(handX + 10)} ${n1(top + 26)} ${n1(handX + 4)} ${n1(handY - 20)}"
      fill="none" stroke="${hex(sp.accent, 0.55)}" stroke-width="1.6" stroke-linecap="round"/>` : ""}
  </g>`;
}

function humanGourd(sp, L) {
  const { hx, hy, hr, sw } = L;
  const gx = hx - sw - 11;
  const gy = hy + hr * 0.98 + 44;
  return `<g transform="rotate(-16 ${n1(gx)} ${n1(gy)})">
    <circle cx="${n1(gx)}" cy="${n1(gy + 5)}" r="7.4" fill="#c98a3c" stroke="#7a4f1e" stroke-width="1.4"/>
    <circle cx="${n1(gx)}" cy="${n1(gy - 6)}" r="5" fill="#c98a3c" stroke="#7a4f1e" stroke-width="1.4"/>
    <rect x="${n1(gx - 2.2)}" y="${n1(gy - 14)}" width="4.4" height="5" rx="1.6" fill="#8a5a26"/>
    <path d="M${n1(gx - 6)} ${n1(gy + 5)} q6 3 12 0" fill="none" stroke="${sp.accent}" stroke-width="1.5"/>
    <path d="M${n1(gx + 2)} ${n1(gy - 11)} q7 5 3 13" fill="none" stroke="${sp.accent}" stroke-width="1.4" stroke-linecap="round"/>
  </g>`;
}

function humanSVG(sp, stage, mood) {
  const L = { hx: 100, ...HUMAN[stage] };
  const cfg = MOODS[mood] || MOODS.calm;
  return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-${stage} mood-${cfg.cls}" role="img"
    aria-label="${sp.name} ${stage}">
    <ellipse cx="100" cy="192" rx="${n1(L.robe * 0.9)}" ry="7" fill="rgba(0,0,0,0.4)"/>
    <g class="char-rig ${stage === "babble" ? "hop" : "bob"}">
      ${humanAura(sp, L, L.aura || 0)}
      ${humanHairBack(sp, L)}
      ${L.cloak ? humanCloak(sp, L) : ""}
      ${humanRobe(sp, L)}
      ${humanHeadBase(sp, L)}
      ${humanHairFront(sp, L, mood)}
      ${humanFeatures(sp, L, mood)}
      ${humanWeapon(sp, L)}
      ${L.gourd ? humanGourd(sp, L) : ""}
    </g>
    <g class="fx-layer">${emoteLayer(sp, { hx: 100, hy: L.hy, r: L.hr }, mood)}</g>
  </svg>`;
}

/* ================================================================== 드래곤 */
const DRAGON = {
  babble: { hr: 19, hy: 116, brx: 25, bry: 19, by: 158, wing: 0, horn: 9, spikes: 2, fire: 0, hoard: false },
  first_word: { hr: 22, hy: 106, brx: 29, bry: 22, by: 157, wing: 0.55, horn: 13, spikes: 2, fire: 0 },
  two_words: { hr: 25, hy: 99, brx: 33, bry: 25, by: 156, wing: 0.8, horn: 18, spikes: 3, fire: 0 },
  sentence: { hr: 27, hy: 92, brx: 36, bry: 28, by: 155, wing: 1.05, horn: 23, spikes: 3, fire: 1 },
  talk_back: { hr: 29, hy: 86, brx: 39, bry: 31, by: 154, wing: 1.3, horn: 29, spikes: 4, fire: 2, hoard: true },
};

function dragonWing(sp, L, side, u) {
  const { hx, hy, hr, by, brx, bry, wing } = L;
  if (!wing) return "";
  const ax = hx + side * brx * 0.55;
  const ay = by - bry * 0.95;
  const tipX = hx + side * (brx + 42 * wing);
  const tipY = ay - 44 * wing;
  const midX = hx + side * (brx + 22 * wing);
  const midY = ay - 8 * wing;
  const lowX = hx + side * (brx + 30 * wing);
  const lowY = ay + 26 * wing;
  const m = `M${n1(ax)} ${n1(ay)} Q${n1(midX)} ${n1(midY - 26 * wing)} ${n1(tipX)} ${n1(tipY)}
    Q${n1(tipX - side * 12 * wing)} ${n1(tipY + 30 * wing)} ${n1(lowX)} ${n1(lowY)}
    Q${n1(midX - side * 6)} ${n1(lowY - 4)} ${n1(ax)} ${n1(ay - 2)} Z`;
  return `<g class="dragon-wing">
    <path d="${m}" fill="url(#${u}wing)" stroke="#5c1210" stroke-width="1.6"/>
    <path d="M${n1(ax)} ${n1(ay)} L${n1(tipX)} ${n1(tipY)}" stroke="#6b1613" stroke-width="2.2"/>
    <path d="M${n1(ax)} ${n1(ay)} Q${n1(midX)} ${n1(midY + 2)} ${n1(lowX)} ${n1(lowY)}" stroke="#6b1613" stroke-width="2"/>
    <path d="M${n1(ax)} ${n1(ay)} Q${n1(hx + side * brx * 0.9)} ${n1(ay - 30 * wing)} ${n1(tipX)} ${n1(tipY)}"
      fill="none" stroke="rgba(255,170,110,0.55)" stroke-width="1"/>
    <path d="M${n1(tipX)} ${n1(tipY)} q${n1(side * 4)} ${n1(6 * wing)} ${n1(-side * 3)} ${n1(9 * wing)}" fill="none" stroke="#f2dfb6" stroke-width="1.6"/>
  </g>`;
}

function dragonTail(sp, L) {
  const { hx, by, brx, bry } = L;
  const bx = hx + brx * 0.82;
  return `<g>
    <path d="M${n1(bx - 4)} ${n1(by + bry * 0.3)}
      C${n1(bx + 26)} ${n1(by + bry * 0.55)} ${n1(bx + 36)} ${n1(by - bry * 0.1)} ${n1(bx + 24)} ${n1(by - bry * 0.95)}
      L${n1(bx + 40)} ${n1(by - bry * 1.4)} L${n1(bx + 16)} ${n1(by - bry * 1.06)}
      C${n1(bx + 14)} ${n1(by - bry * 0.3)} ${n1(bx + 4)} ${n1(by + bry * 0.05)} ${n1(bx - 8)} ${n1(by + bry * 0.05)} Z"
      fill="#8e1c16" stroke="#4a0d0a" stroke-width="2"/>
    <path d="M${n1(bx + 6)} ${n1(by - bry * 0.2)} l6 -9 l2 10 Z" fill="#c9342a"/>
    <path d="M${n1(bx + 12)} ${n1(by - bry * 0.55)} l6 -8 l1 9 Z" fill="#c9342a"/>
  </g>`;
}

function dragonBody(sp, L) {
  const { hx, hy, hr, by, brx, bry } = L;
  const neckY = hy + hr * 0.86;
  return `<g>
    <!-- 목 -->
    <path d="M${n1(hx - hr * 0.62)} ${n1(neckY - 2)} L${n1(hx + hr * 0.62)} ${n1(neckY - 2)}
      L${n1(hx + brx * 0.5)} ${n1(by - bry * 0.55)} L${n1(hx - brx * 0.5)} ${n1(by - bry * 0.55)} Z"
      fill="#a9221b" stroke="#4a0d0a" stroke-width="2"/>
    <g fill="#c9342a" stroke="#4a0d0a" stroke-width="1">
      <path d="M${n1(hx - hr * 0.4)} ${n1(neckY + 2)} l${n1(-6)} ${n1(hr * 0.35)} l${n1(9)} ${n1(-hr * 0.2)} Z"/>
      <path d="M${n1(hx + hr * 0.4)} ${n1(neckY + 2)} l6 ${n1(hr * 0.35)} l-9 ${n1(-hr * 0.2)} Z"/>
    </g>
    <ellipse cx="${n1(hx)}" cy="${n1(by)}" rx="${n1(brx)}" ry="${n1(bry)}" fill="#a9221b" stroke="#4a0d0a" stroke-width="2.4"/>
    <ellipse cx="${n1(hx)}" cy="${n1(by + bry * 0.22)}" rx="${n1(brx * 0.6)}" ry="${n1(bry * 0.66)}" fill="#e0a24b" opacity="0.96"/>
    <g stroke="#a86a25" stroke-width="1.1" opacity="0.9" fill="none">
      <path d="M${n1(hx - brx * 0.44)} ${n1(by - bry * 0.04)} q${n1(brx * 0.44)} ${n1(bry * 0.16)} ${n1(brx * 0.88)} 0"/>
      <path d="M${n1(hx - brx * 0.4)} ${n1(by + bry * 0.2)} q${n1(brx * 0.4)} ${n1(bry * 0.16)} ${n1(brx * 0.8)} 0"/>
      <path d="M${n1(hx - brx * 0.34)} ${n1(by + bry * 0.44)} q${n1(brx * 0.34)} ${n1(bry * 0.14)} ${n1(brx * 0.68)} 0"/>
    </g>
    <!-- 등 가시 -->
    <g fill="#7d1512" stroke="#4a0d0a" stroke-width="1.3">
      <path d="M${n1(hx - brx * 0.78)} ${n1(by - bry * 0.3)} l${n1(-9)} ${n1(-12)} l${n1(14)} 4 Z"/>
      <path d="M${n1(hx + brx * 0.78)} ${n1(by - bry * 0.3)} l9 -12 l-14 4 Z"/>
      <path d="M${n1(hx - brx * 0.3)} ${n1(by - bry * 0.92)} l${n1(-4)} ${n1(-11)} l${n1(10)} 3 Z"/>
      <path d="M${n1(hx + brx * 0.3)} ${n1(by - bry * 0.92)} l4 -11 l-10 3 Z"/>
    </g>
  </g>`;
}

function dragonFeet(sp, L) {
  const { hx, by, brx, bry } = L;
  const y = by + bry * 0.9;
  const leg = (x) => `<g transform="translate(${n1(x)} ${n1(y)})">
    <rect x="-7" y="${n1(-bry * 0.5)}" width="14" height="${n1(bry * 0.55)}" rx="6" fill="#a9221b" stroke="#4a0d0a" stroke-width="1.4"/>
    <ellipse cx="0" cy="0" rx="${n1(brx * 0.27)}" ry="${n1(bry * 0.16)}" fill="#8e1c16" stroke="#4a0d0a" stroke-width="1.5"/>
    <g fill="#f2dfb6" stroke="#8a6a3a" stroke-width="0.8">
      <path d="M${n1(-brx * 0.22)} ${n1(bry * 0.1)} l-4 6 l6 -1 Z"/>
      <path d="M-3 ${n1(bry * 0.13)} l-1 7 l5 -3 Z"/>
      <path d="M${n1(brx * 0.22)} ${n1(bry * 0.1)} l4 6 l-6 -1 Z"/>
    </g>
  </g>`;
  return leg(hx - brx * 0.52) + leg(hx + brx * 0.52);
}

function dragonHead(sp, L, mood) {
  const { hx, hy, hr, horn, spikes } = L;
  const ex = hr * 0.44;
  const ey = hy - hr * 0.16;
  const er = hr * 0.19;
  const mouthY = hy + hr * 0.7;
  const open = mood === "excited" || mood === "eating";

  const eye = (side) => {
    const cx = hx + ex * side;
    if (mood === "sleepy") {
      return `<path d="M${n1(cx - er)} ${n1(ey)} q${n1(er)} ${n1(er * 0.45)} ${n1(er * 2)} 0" fill="none" stroke="#2a0a08" stroke-width="2.1" stroke-linecap="round"/>`;
    }
    if (mood === "eating") {
      return `<path d="M${n1(cx - er * 1.1)} ${n1(ey + er * 0.2)} q${n1(er * 1.1)} -${n1(er * 0.9)} ${n1(er * 2.2)} 0" fill="none" stroke="#2a0a08" stroke-width="2.2" stroke-linecap="round"/>`;
    }
    return `<g>
      <ellipse cx="${n1(cx)}" cy="${n1(ey)}" rx="${n1(er * 1.12)}" ry="${n1(er * (mood === "excited" ? 1.1 : 0.92))}" fill="${mood === "excited" ? "#ffdf7a" : "#f2c14e"}" stroke="#2a0a08" stroke-width="1.6"/>
      <ellipse cx="${n1(cx)}" cy="${n1(ey + er * 0.02)}" rx="${n1(er * 0.26)}" ry="${n1(er * 0.82)}" fill="#1a0605"/>
      <circle cx="${n1(cx - er * 0.36)}" cy="${n1(ey - er * 0.3)}" r="${n1(er * 0.15)}" fill="#fff8e0"/>
      <path d="M${n1(cx - er * 1.45)} ${n1(ey - er * 1.15)} Q${n1(cx)} ${n1(ey - er * 0.9)} ${n1(cx + er * 1.4)} ${n1(ey - er * 1.3)}"
        fill="none" stroke="#5c1210" stroke-width="2.4" stroke-linecap="round"/>
    </g>`;
  };

  const jaw = open
    ? `<g>
        <path d="M${n1(hx - hr * 0.5)} ${n1(mouthY)} Q${n1(hx)} ${n1(mouthY + hr * 0.4)} ${n1(hx + hr * 0.5)} ${n1(mouthY)}
          Q${n1(hx)} ${n1(mouthY + hr * 0.78)} ${n1(hx - hr * 0.5)} ${n1(mouthY)} Z" fill="#3d0706"/>
        <path d="M${n1(hx - hr * 0.38)} ${n1(mouthY + hr * 0.05)} l${n1(hr * 0.1)} ${n1(hr * 0.26)} l${n1(hr * 0.08)} -${n1(hr * 0.22)} Z" fill="#f6ead8"/>
        <path d="M${n1(hx + hr * 0.38)} ${n1(mouthY + hr * 0.05)} l${n1(-hr * 0.1)} ${n1(hr * 0.26)} l${n1(-hr * 0.08)} -${n1(hr * 0.22)} Z" fill="#f6ead8"/>
        <path d="M${n1(hx - hr * 0.2)} ${n1(mouthY + hr * 0.5)} q${n1(hr * 0.2)} ${n1(hr * 0.12)} ${n1(hr * 0.4)} 0"
          fill="none" stroke="#e0564a" stroke-width="2" stroke-linecap="round"/>
      </g>`
    : `<g>
        <path d="M${n1(hx - hr * 0.48)} ${n1(mouthY)} Q${n1(hx)} ${n1(mouthY + hr * 0.18)} ${n1(hx + hr * 0.48)} ${n1(mouthY)}"
          fill="none" stroke="#3d0706" stroke-width="2.6" stroke-linecap="round"/>
        <path d="M${n1(hx - hr * 0.34)} ${n1(mouthY + hr * 0.01)} l${n1(hr * 0.05)} ${n1(hr * 0.12)} l${n1(hr * 0.05)} -${n1(hr * 0.1)} Z" fill="#f6ead8"/>
        <path d="M${n1(hx + hr * 0.34)} ${n1(mouthY + hr * 0.01)} l${n1(-hr * 0.05)} ${n1(hr * 0.12)} l${n1(-hr * 0.05)} -${n1(hr * 0.1)} Z" fill="#f6ead8"/>
      </g>`;

  return `<g class="char-head">
    <!-- 뿔 -->
    <g fill="#f2dfb6" stroke="#8a6a3a" stroke-width="1.3" stroke-linejoin="round">
      <path d="M${n1(hx - hr * 0.56)} ${n1(hy - hr * 0.38)}
        C${n1(hx - hr * 0.98)} ${n1(hy - hr * 0.52)} ${n1(hx - hr * 1.16)} ${n1(hy - hr * 0.86)} ${n1(hx - hr * 1.06)} ${n1(hy - hr * 1.2 - horn * 0.55)}
        L${n1(hx - hr * 0.86)} ${n1(hy - hr * 1.04 - horn * 0.42)}
        C${n1(hx - hr * 0.95)} ${n1(hy - hr * 0.8)} ${n1(hx - hr * 0.76)} ${n1(hy - hr * 0.62)} ${n1(hx - hr * 0.28)} ${n1(hy - hr * 0.54)} Z"/>
      <path d="M${n1(hx + hr * 0.56)} ${n1(hy - hr * 0.38)}
        C${n1(hx + hr * 0.98)} ${n1(hy - hr * 0.52)} ${n1(hx + hr * 1.16)} ${n1(hy - hr * 0.86)} ${n1(hx + hr * 1.06)} ${n1(hy - hr * 1.2 - horn * 0.55)}
        L${n1(hx + hr * 0.86)} ${n1(hy - hr * 1.04 - horn * 0.42)}
        C${n1(hx + hr * 0.95)} ${n1(hy - hr * 0.8)} ${n1(hx + hr * 0.76)} ${n1(hy - hr * 0.62)} ${n1(hx + hr * 0.28)} ${n1(hy - hr * 0.54)} Z"/>
      <path d="M${n1(hx - hr * 0.96)} ${n1(hy - hr * 0.72)} q${n1(-hr * 0.08)} ${n1(-hr * 0.18)} ${n1(hr * 0.04)} ${n1(-hr * 0.3)}"
        fill="none" stroke="#cbb58f" stroke-width="0.9"/>
      <path d="M${n1(hx + hr * 0.96)} ${n1(hy - hr * 0.72)} q${n1(hr * 0.08)} ${n1(-hr * 0.18)} ${n1(-hr * 0.04)} ${n1(-hr * 0.3)}"
        fill="none" stroke="#cbb58f" stroke-width="0.9"/>
    </g>
    <!-- 볼 지느러미 -->
    ${Array.from({ length: spikes }, (_, i) => {
      const y = hy + hr * (-0.05 + i * 0.2);
      return `<g fill="#8e1c16" stroke="#4a0d0a" stroke-width="1.1">
        <path d="M${n1(hx - hr * 0.86)} ${n1(y)} l${n1(-hr * 0.62)} ${n1(hr * 0.16)} l${n1(hr * 0.44)} ${n1(hr * 0.3)} Z"/>
        <path d="M${n1(hx + hr * 0.86)} ${n1(y)} l${n1(hr * 0.62)} ${n1(hr * 0.16)} l${n1(-hr * 0.44)} ${n1(hr * 0.3)} Z"/>
      </g>`;
    }).join("")}
    <!-- 머리 -->
    <ellipse cx="${n1(hx)}" cy="${n1(hy)}" rx="${n1(hr * 1.04)}" ry="${n1(hr * 0.86)}" fill="#b3261e" stroke="#4a0d0a" stroke-width="2.6"/>
    <!-- 이마 판 -->
    <path d="M${n1(hx - hr * 0.8)} ${n1(hy - hr * 0.5)} Q${n1(hx)} ${n1(hy - hr * 0.86)} ${n1(hx + hr * 0.8)} ${n1(hy - hr * 0.5)}
      Q${n1(hx)} ${n1(hy - hr * 0.58)} ${n1(hx - hr * 0.8)} ${n1(hy - hr * 0.5)} Z" fill="#7d1512" opacity="0.85"/>
    <!-- 주둥이 -->
    <path d="M${n1(hx - hr * 0.5)} ${n1(hy - hr * 0.02)}
      C${n1(hx - hr * 0.64)} ${n1(hy + hr * 0.4)} ${n1(hx - hr * 0.56)} ${n1(hy + hr * 0.64)} ${n1(hx - hr * 0.4)} ${n1(hy + hr * 0.74)}
      L${n1(hx + hr * 0.4)} ${n1(hy + hr * 0.74)}
      C${n1(hx + hr * 0.56)} ${n1(hy + hr * 0.64)} ${n1(hx + hr * 0.64)} ${n1(hy + hr * 0.4)} ${n1(hx + hr * 0.5)} ${n1(hy - hr * 0.02)} Z"
      fill="#c9342a" stroke="#4a0d0a" stroke-width="1.6"/>
    <path d="M${n1(hx)} ${n1(hy - hr * 0.02)} q${n1(hr * 0.05)} ${n1(hr * 0.34)} 0 ${n1(hr * 0.7)}"
      fill="none" stroke="#a02018" stroke-width="1.2" opacity="0.7"/>
    <ellipse cx="${n1(hx)}" cy="${n1(hy + hr * 0.56)}" rx="${n1(hr * 0.34)}" ry="${n1(hr * 0.1)}" fill="#8e1c16" opacity="0.55"/>
    <circle cx="${n1(hx - hr * 0.13)}" cy="${n1(hy + hr * 0.5)}" r="${n1(hr * 0.05)}" fill="#3d0706"/>
    <circle cx="${n1(hx + hr * 0.13)}" cy="${n1(hy + hr * 0.5)}" r="${n1(hr * 0.05)}" fill="#3d0706"/>
    ${eye(-1)}${eye(1)}
    ${jaw}
    <path d="M${n1(hx - hr * 0.46)} ${n1(hy - hr * 0.72)} q${n1(hr * 0.2)} ${n1(-hr * 0.14)} ${n1(hr * 0.4)} 0"
      fill="none" stroke="#f0b46a" stroke-width="1.4" opacity="0.55"/>
  </g>`;
}

function dragonFire(sp, L, mood, level) {
  const { hx, hy, hr } = L;
  if (!level) return "";
  const y = hy + hr * 0.62;
  const flame = (x, s, o) => `<path d="M${n1(x)} ${n1(y)} c${n1(-6 * s)} ${n1(8 * s)} ${n1(-2 * s)} ${n1(16 * s)} ${n1(4 * s)} ${n1(16 * s)} c${n1(6 * s)} 0 ${n1(9 * s)} ${n1(-8 * s)} ${n1(3 * s)} ${n1(-16 * s)} c${n1(-1 * s)} ${n1(5 * s)} ${n1(-5 * s)} ${n1(1 * s)} ${n1(-7 * s)} ${n1(-5 * s)} Z" fill="${o}"/>`;
  if (level === 1) {
    return `<g class="dragon-flame" opacity="0.9">${flame(hx + hr * 0.8, 0.7, "#ff8a3d")}${flame(hx + hr * 0.95, 0.45, "#ffd257")}</g>`;
  }
  return `<g class="dragon-flame">
      ${flame(hx, 1.5, hex(sp.accent, 0.28))}
      ${flame(hx + hr * 0.9, 0.9, "#ff8a3d")}
      ${flame(hx - hr * 0.95, 0.7, "#ff5b2e")}
      ${flame(hx + hr * 0.2, 0.5, "#ffd257")}
    </g>`;
}

function dragonHoard(sp, L) {
  const { hx, by, brx, bry } = L;
  const y = by + bry * 1.02;
  const coins = [];
  for (let i = 0; i < 9; i += 1) {
    const cx = hx - brx * 0.9 + i * (brx * 0.22);
    const cy = y + (i % 2) * 3 - (i % 3) * 1.5;
    coins.push(`<ellipse cx="${n1(cx)}" cy="${n1(cy)}" rx="5" ry="2.6" fill="#f2c14e" stroke="#a87a1c" stroke-width="1"/>`);
  }
  return `<g class="dragon-hoard">
    <ellipse cx="${n1(hx)}" cy="${n1(y + 3)}" rx="${n1(brx * 1.15)}" ry="${n1(bry * 0.24)}" fill="#c99a2e" opacity="0.55"/>
    ${coins.join("")}
    <path d="M${n1(hx + brx * 0.55)} ${n1(y - 2)} l4 -7 l4 7 l-4 3 Z" fill="#8ee0d0" stroke="#3f9f87" stroke-width="0.8"/>
  </g>`;
}

function dragonSVG(sp, stage, mood) {
  const L = { hx: 100, ...DRAGON[stage] };
  const u = uid();
  const cfg = MOODS[mood] || MOODS.calm;
  return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-${stage} mood-${cfg.cls}" role="img"
    aria-label="${sp.name} ${stage}">
    <defs>
      <linearGradient id="${u}wing" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#d8452f"/><stop offset="100%" stop-color="#6d110d"/>
      </linearGradient>
    </defs>
    <ellipse cx="100" cy="${n1(L.by + L.bry * 1.02)}" rx="${n1(L.brx * 1.3)}" ry="7" fill="rgba(0,0,0,0.4)"/>
    <g class="char-rig ${stage === "babble" ? "hop" : "bob"}">
      ${dragonWing(sp, L, -1, u)}
      ${dragonWing(sp, L, 1, u)}
      ${dragonTail(sp, L)}
      ${dragonBody(sp, L)}
      ${dragonFeet(sp, L)}
      <g transform="translate(0 ${n1((L.hy + L.hr * 0.9 - L.by + L.bry * 0.8) * 0.0)})">
        ${dragonHead(sp, L, mood)}
      </g>
      ${dragonFire(sp, L, mood, L.fire)}
    </g>
    ${L.hoard ? dragonHoard(sp, L) : ""}
    <g class="fx-layer">${emoteLayer(sp, { hx: 100, hy: L.hy, r: L.hr * 1.2 }, mood)}</g>
  </svg>`;
}

/* ================================================================== 고양이 */
const LOOK = {
  babble: { r: 29, hx: 100, hy: 108, brx: 24, bry: 20, by: 158, prop: "shell" },
  first_word: { r: 34, hx: 100, hy: 102, brx: 29, bry: 24, by: 158, prop: "scarf" },
  two_words: { r: 37, hx: 100, hy: 98, brx: 32, bry: 27, by: 158, prop: "hat" },
  sentence: { r: 40, hx: 100, hy: 95, brx: 35, bry: 30, by: 159, prop: "book" },
  talk_back: { r: 43, hx: 100, hy: 92, brx: 38, bry: 33, by: 159, prop: "mic" },
};

const CAT_MOODS = {
  excited: { eyes: "star", mouth: "open", fx: ["star", "spark", "spark"], cls: "excited" },
  eating: { eyes: "happy", mouth: "open", fx: ["spark", "spark"], cls: "study" },
  hungry: { eyes: "sad", mouth: "wavy", fx: ["drop", "smoke"], cls: "hungry" },
  calm: { eyes: "normal", mouth: "smile", fx: ["spark"], cls: "calm" },
  sleepy: { eyes: "sleep", mouth: "tiny", fx: ["sleep"], cls: "sleepy" },
};

function catEyes(sp, look, mood) {
  const { hx, hy, r } = look;
  const ex = r * 0.4;
  const ey = hy + r * 0.06;
  const rx = r * 0.15;
  const ry = r * 0.2;
  const mode = (CAT_MOODS[mood] || CAT_MOODS.calm).eyes;
  const dark = "#2c2430";
  const eye = (cx) => {
    if (mode === "happy") {
      return `<path d="M${n1(cx - rx * 1.1)} ${n1(ey + ry * 0.12)} q${n1(rx * 1.1)} -${n1(ry * 0.95)} ${n1(rx * 2.2)} 0"
        fill="none" stroke="${dark}" stroke-width="${n1(2.4 + r * 0.02)}" stroke-linecap="round"/>`;
    }
    if (mode === "sleep") {
      return `<path d="M${n1(cx - rx * 1.05)} ${n1(ey - ry * 0.05)} q${n1(rx * 1.05)} ${n1(ry * 0.5)} ${n1(rx * 2.1)} 0"
        fill="none" stroke="${dark}" stroke-width="${n1(2.2 + r * 0.02)}" stroke-linecap="round"/>`;
    }
    if (mode === "sad") {
      return `<g>
        <ellipse cx="${n1(cx)}" cy="${n1(ey + ry * 0.12)}" rx="${n1(rx * 0.94)}" ry="${n1(ry * 0.86)}" fill="${dark}"/>
        <path d="M${n1(cx - rx * 1.25)} ${n1(ey - ry * 0.62)} q${n1(rx * 1.2)} -${n1(ry * 0.25)} ${n1(rx * 2.4)} ${n1(ry * 0.1)}"
          fill="none" stroke="${sp.line}" stroke-width="${n1(2 + r * 0.02)}" stroke-linecap="round" opacity="0.75"/>
        <ellipse cx="${n1(cx - rx * 0.36)}" cy="${n1(ey - ry * 0.42)}" rx="${n1(rx * 0.5)}" ry="${n1(ry * 0.42)}" fill="#fff" opacity="0.9"/>
      </g>`;
    }
    if (mode === "star") {
      return `<g>
        <ellipse cx="${n1(cx)}" cy="${n1(ey)}" rx="${n1(rx * 1.02)}" ry="${n1(ry * 1.02)}" fill="${dark}"/>
        <path d="M${n1(cx)} ${n1(ey - ry * 0.72)} L${n1(cx + rx * 0.28)} ${n1(ey - ry * 0.18)}
          L${n1(cx + rx * 0.86)} ${n1(ey)} L${n1(cx + rx * 0.28)} ${n1(ey + ry * 0.18)}
          L${n1(cx)} ${n1(ey + ry * 0.72)} L${n1(cx - rx * 0.28)} ${n1(ey + ry * 0.18)}
          L${n1(cx - rx * 0.86)} ${n1(ey)} L${n1(cx - rx * 0.28)} ${n1(ey - ry * 0.18)} Z"
          fill="#ffe6a6"/>
      </g>`;
    }
    return `<g>
      <ellipse cx="${n1(cx)}" cy="${n1(ey)}" rx="${n1(rx)}" ry="${n1(ry)}" fill="${dark}"/>
      <ellipse cx="${n1(cx - rx * 0.34)}" cy="${n1(ey - ry * 0.4)}" rx="${n1(rx * 0.42)}" ry="${n1(ry * 0.36)}" fill="#fff" opacity="0.92"/>
      <circle cx="${n1(cx + rx * 0.38)}" cy="${n1(ey + ry * 0.38)}" r="${n1(rx * 0.24)}" fill="#fff" opacity="0.8"/>
    </g>`;
  };
  return eye(hx - ex) + eye(hx + ex);
}

function catMouth(sp, look, mood) {
  const { hx, hy, r } = look;
  const my = hy + r * 0.42;
  const mode = (CAT_MOODS[mood] || CAT_MOODS.calm).mouth;
  const dark = "#3a2a2a";
  const w = Math.max(4.5, r * 0.12);
  if (mode === "open") {
    return `<g>
      <ellipse cx="${n1(hx)}" cy="${n1(my + 1)}" rx="${n1(w * 1.15)}" ry="${n1(w * 0.95)}" fill="#6b2d2a"/>
      <path d="M${n1(hx - w * 0.6)} ${n1(my + w * 1.25)} q${n1(w * 0.6)} -${n1(w * 0.4)} ${n1(w * 1.2)} 0 Z" fill="#e88a92"/>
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
  return `<path d="M${n1(hx - w)} ${n1(my - w * 0.1)} q${n1(w * 0.5)} ${n1(w * 0.6)} ${n1(w)} 0
    q${n1(w * 0.5)} ${n1(w * 0.6)} ${n1(w)} 0" fill="none" stroke="${dark}"
    stroke-width="${n1(1.9 + r * 0.01)}" stroke-linecap="round"/>`;
}

function catSnout(sp, look) {
  const { hx, hy, r } = look;
  const my = hy + r * 0.42;
  const noseY = hy + r * 0.3;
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

function catEars(sp, look) {
  const { hx, hy, r } = look;
  const l = sp.line;
  const sw = n1(2 + r * 0.035);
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
}

function catTail(sp, look) {
  const { hx, brx, bry, by } = look;
  return `<g>
    <path d="M${n1(hx + brx * 0.86)} ${n1(by + bry * 0.5)}
      q${n1(brx * 0.62)} ${n1(bry * 0.12)} ${n1(brx * 0.5)} -${n1(bry * 0.6)}
      q-${n1(brx * 0.1)} -${n1(bry * 0.62)} -${n1(brx * 0.6)} -${n1(bry * 0.42)}"
      fill="none" stroke="${sp.fur}" stroke-width="${n1(bry * 0.34)}" stroke-linecap="round"/>
    <path d="M${n1(hx + brx * 0.86)} ${n1(by + bry * 0.5)}
      q${n1(brx * 0.62)} ${n1(bry * 0.12)} ${n1(brx * 0.5)} -${n1(bry * 0.6)}
      q-${n1(brx * 0.1)} -${n1(bry * 0.62)} -${n1(brx * 0.6)} -${n1(bry * 0.42)}"
      fill="none" stroke="${sp.line}" stroke-width="${n1(bry * 0.08)}" stroke-linecap="round" opacity="0.35"/>
  </g>`;
}

function catProp(sp, look, stageKey) {
  const { hx, hy, r, brx, bry, by } = look;
  const prop = (LOOK[stageKey] || {}).prop;
  if (prop === "scarf") {
    const y = hy + r * 0.76;
    return `<g>
      <rect x="${n1(hx - r * 0.58)}" y="${n1(y)}" width="${n1(r * 1.16)}" height="${n1(r * 0.3)}"
        rx="${n1(r * 0.14)}" fill="${sp.accent}" stroke="${sp.line}" stroke-width="1.6"/>
      <path d="M${n1(hx + r * 0.3)} ${n1(y + r * 0.22)} q${n1(r * 0.2)} ${n1(r * 0.24)} ${n1(r * 0.05)} ${n1(r * 0.5)}
        l${n1(r * 0.32)} -${n1(r * 0.1)} q${n1(r * 0.02)} -${n1(r * 0.28)} -${n1(r * 0.08)} -${n1(r * 0.44)} Z"
        fill="${sp.accent2}" opacity="0.95"/>
    </g>`;
  }
  if (prop === "book") {
    const bx = hx;
    const byy = by + bry * 0.18;
    return `<g>
      <path d="M${n1(bx - brx * 0.62)} ${n1(byy - bry * 0.2)} q${n1(brx * 0.34)} -${n1(bry * 0.16)} ${n1(brx * 0.62)} ${n1(bry * 0.04)}
        l0 ${n1(bry * 0.48)} q-${n1(brx * 0.3)} -${n1(bry * 0.16)} -${n1(brx * 0.62)} -${n1(bry * 0.02)} Z"
        fill="#fdf6e8" stroke="${sp.line}" stroke-width="1.6"/>
      <path d="M${n1(bx + brx * 0.62)} ${n1(byy - bry * 0.2)} q-${n1(brx * 0.34)} -${n1(bry * 0.16)} -${n1(brx * 0.62)} ${n1(bry * 0.04)}
        l0 ${n1(bry * 0.48)} q${n1(brx * 0.3)} -${n1(bry * 0.16)} ${n1(brx * 0.62)} -${n1(bry * 0.02)} Z"
        fill="#fffdf7" stroke="${sp.line}" stroke-width="1.6"/>
      <path d="M${n1(bx)} ${n1(byy - bry * 0.16)} v${n1(bry * 0.5)}" stroke="${sp.line}" stroke-width="1.4"/>
    </g>`;
  }
  if (prop === "mic") {
    if (sp.key === "cat") {
      const mx = hx + brx * 0.72;
      const my = by - bry * 0.26;
      return `<g transform="rotate(20 ${n1(mx)} ${n1(my)})">
        <rect x="${n1(mx - r * 0.085)}" y="${n1(my - r * 0.3)}" width="${n1(r * 0.17)}" height="${n1(r * 0.22)}"
          rx="${n1(r * 0.085)}" fill="#c8cfd8" stroke="#3a2a2a" stroke-width="1.1"/>
        <g stroke="#7d8896" stroke-width="0.8" opacity="0.9">
          <path d="M${n1(mx - r * 0.05)} ${n1(my - r * 0.26)} h${n1(r * 0.1)}"/>
          <path d="M${n1(mx - r * 0.05)} ${n1(my - r * 0.21)} h${n1(r * 0.1)}"/>
          <path d="M${n1(mx - r * 0.05)} ${n1(my - r * 0.16)} h${n1(r * 0.1)}"/>
        </g>
        <rect x="${n1(mx - r * 0.035)}" y="${n1(my - r * 0.09)}" width="${n1(r * 0.07)}" height="${n1(r * 0.26)}"
          rx="${n1(r * 0.03)}" fill="${sp.accent2}" stroke="#3a2a2a" stroke-width="0.8"/>
        <path d="M${n1(mx - r * 0.03)} ${n1(my + r * 0.17)} h${n1(r * 0.06)}" stroke="#3a2a2a" stroke-width="1"/>
      </g>`;
    }
  }
  return "";
}

function catHeadProp(sp, look, stageKey) {
  const { hx, hy, r } = look;
  const prop = (LOOK[stageKey] || {}).prop;
  if (prop === "shell") {
    const edge = hy - r * 0.3;
    const w = r * 0.98;
    const top = edge - r * 0.62;
    return `<g>
      <path d="M${n1(hx - w)} ${n1(edge)}
        A ${n1(w)} ${n1(r * 1.02)} 0 0 1 ${n1(hx + w)} ${n1(edge)}
        L${n1(hx + w * 0.78)} ${n1(edge + r * 0.16)} L${n1(hx + w * 0.56)} ${n1(edge)}
        L${n1(hx + w * 0.34)} ${n1(edge + r * 0.2)} L${n1(hx + w * 0.1)} ${n1(edge)}
        L${n1(hx - w * 0.14)} ${n1(edge + r * 0.2)} L${n1(hx - w * 0.36)} ${n1(edge)}
        L${n1(hx - w * 0.58)} ${n1(edge + r * 0.16)} L${n1(hx - w * 0.78)} ${n1(edge)} Z"
        fill="#f6e6c8" stroke="#cbb184" stroke-width="${n1(2 + r * 0.03)}" stroke-linejoin="round"/>
      <circle cx="${n1(hx - w * 0.38)}" cy="${n1(top + r * 0.42)}" r="${n1(r * 0.09)}" fill="#dcbf92"/>
      <circle cx="${n1(hx + w * 0.2)}" cy="${n1(top + r * 0.3)}" r="${n1(r * 0.065)}" fill="#dcbf92"/>
      <circle cx="${n1(hx + w * 0.52)}" cy="${n1(top + r * 0.58)}" r="${n1(r * 0.075)}" fill="#dcbf92"/>
    </g>`;
  }
  if (prop === "hat") {
    const base = hy - r * 0.26;
    const w = 0.8;
    return `<g>
      <path d="M${n1(hx - r * w)} ${n1(base)}
        A ${n1(r * w)} ${n1(r * 0.98)} 0 0 1 ${n1(hx + r * w)} ${n1(base)} Z"
        fill="${sp.accent}" stroke="${sp.line}" stroke-width="1.8"/>
      <path d="M${n1(hx - r * w * 0.62)} ${n1(base - r * 0.34)} q${n1(r * w * 0.62)} -${n1(r * 0.2)} ${n1(r * w * 1.24)} 0"
        fill="none" stroke="#ffffff" stroke-width="1.6" opacity="0.4"/>
      <rect x="${n1(hx - r * (w + 0.05))}" y="${n1(base - r * 0.1)}" width="${n1(r * (w + 0.05) * 2)}"
        height="${n1(r * 0.2)}" rx="${n1(r * 0.1)}" fill="${sp.accent2}" opacity="0.6"/>
    </g>`;
  }
  if (prop === "crown") {
    const base = hy - r * 0.8;
    return `<g>
      <path d="M${n1(hx - r * 0.56)} ${n1(base)} L${n1(hx - r * 0.47)} ${n1(base - r * 0.34)}
        L${n1(hx - r * 0.24)} ${n1(base - r * 0.12)} L${n1(hx)} ${n1(base - r * 0.4)}
        L${n1(hx + r * 0.24)} ${n1(base - r * 0.12)} L${n1(hx + r * 0.47)} ${n1(base - r * 0.34)}
        L${n1(hx + r * 0.56)} ${n1(base)} Z"
        fill="#e8c66a" stroke="#a87a1c" stroke-width="1.8" stroke-linejoin="round"/>
      <circle cx="${n1(hx)}" cy="${n1(base - r * 0.08)}" r="${n1(r * 0.07)}" fill="#e0475a" stroke="#a87a1c" stroke-width="1"/>
    </g>`;
  }
  if (prop === "leaf") {
    const x = hx + r * 0.78;
    const y = hy - r * 0.62;
    return `<g transform="translate(${n1(x)} ${n1(y)}) rotate(18)">
      <path d="M0 0 q10 -12 21 -9 q1 12 -16 15 q-4 1 -5 -6 Z" fill="#8ed07d" stroke="#5aa64c" stroke-width="1.6"/>
      <path d="M2 -1 q8 -1 15 -6" fill="none" stroke="#5aa64c" stroke-width="1.2" stroke-linecap="round"/>
    </g>`;
  }
  return "";
}

function catSVG(sp, stage, mood) {
  const look = LOOK[stage];
  const cfg = CAT_MOODS[mood] || CAT_MOODS.calm;
  const { hx, hy, r, brx, bry, by } = look;
  const feetY = by + bry * 0.82;
  const footDx = brx * 0.44;
  const headProp = catHeadProp(sp, look, stage);
  return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-${stage} mood-${cfg.cls}" role="img"
    aria-label="${sp.name} ${stage}">
    <ellipse cx="100" cy="${n1(feetY + 10)}" rx="${n1(brx * 1.02)}" ry="${n1(bry * 0.2)}" fill="rgba(0,0,0,0.32)"/>
    <g class="char-rig ${stage === "babble" ? "hop" : "bob"}">
      ${catTail(sp, look)}
      <ellipse cx="${n1(hx - footDx)}" cy="${n1(feetY)}" rx="${n1(brx * 0.24)}" ry="${n1(bry * 0.15)}"
        fill="${sp.furDark}" stroke="${sp.line}" stroke-width="1.6"/>
      <ellipse cx="${n1(hx + footDx)}" cy="${n1(feetY)}" rx="${n1(brx * 0.24)}" ry="${n1(bry * 0.15)}"
        fill="${sp.furDark}" stroke="${sp.line}" stroke-width="1.6"/>
      <ellipse cx="${n1(hx)}" cy="${n1(by)}" rx="${n1(brx)}" ry="${n1(bry)}"
        fill="${sp.fur}" stroke="${sp.line}" stroke-width="${n1(2.4 + r * 0.03)}"/>
      <ellipse cx="${n1(hx)}" cy="${n1(by + bry * 0.24)}" rx="${n1(brx * 0.56)}" ry="${n1(bry * 0.54)}"
        fill="${sp.belly}" opacity="0.92"/>
      <ellipse cx="${n1(hx - brx * 0.94)}" cy="${n1(by - bry * 0.06)}" rx="${n1(brx * 0.16)}" ry="${n1(bry * 0.3)}"
        fill="${sp.fur}" stroke="${sp.line}" stroke-width="1.6" transform="rotate(24 ${n1(hx - brx * 0.94)} ${n1(by - bry * 0.06)})"/>
      <ellipse cx="${n1(hx + brx * 0.94)}" cy="${n1(by - bry * 0.06)}" rx="${n1(brx * 0.16)}" ry="${n1(bry * 0.3)}"
        fill="${sp.fur}" stroke="${sp.line}" stroke-width="1.6" transform="rotate(-24 ${n1(hx + brx * 0.94)} ${n1(by - bry * 0.06)})"/>
      ${catProp(sp, look, stage)}
      <g class="char-head">
        ${catEars(sp, look)}
        <ellipse cx="${n1(hx)}" cy="${n1(hy)}" rx="${n1(r)}" ry="${n1(r * 0.96)}"
          fill="${sp.fur}" stroke="${sp.line}" stroke-width="${n1(2.4 + r * 0.035)}"/>
        <g fill="${sp.furDark}" opacity="0.55">
          <path d="M${n1(hx - r * 0.2)} ${n1(hy - r * 0.92)} q${n1(r * 0.1)} ${n1(r * 0.16)} ${n1(r * 0.2)} 0"
            stroke="${sp.furDark}" stroke-width="3" fill="none" stroke-linecap="round"/>
          <path d="M${n1(hx + r * 0.08)} ${n1(hy - r * 0.94)} q${n1(r * 0.08)} ${n1(r * 0.14)} ${n1(r * 0.18)} -${n1(r * 0.02)}"
            stroke="${sp.furDark}" stroke-width="3" fill="none" stroke-linecap="round"/>
        </g>
        ${catSnout(sp, look)}
        ${catEyes(sp, look, mood)}
        ${catMouth(sp, look, mood)}
        ${headProp}
      </g>
    </g>
    <g class="fx-layer">${emoteLayer(sp, look, mood)}</g>
  </svg>`;
}

/* ================================================================== 알 */
function eggArt(sp, mood) {
  const cfg = MOODS[mood] || MOODS.calm;
  const u = uid();
  if (sp.key === "gwangma") {
    return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-egg mood-${cfg.cls}" role="img"
      aria-label="${sp.name} 알">
      <defs>
        <radialGradient id="${u}orb" cx="38%" cy="30%" r="72%">
          <stop offset="0%" stop-color="#3c3550"/><stop offset="55%" stop-color="#1d1a26"/><stop offset="100%" stop-color="#0a090e"/>
        </radialGradient>
        <radialGradient id="${u}glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="rgba(230,57,70,0.5)"/><stop offset="100%" stop-color="rgba(230,57,70,0)"/>
        </radialGradient>
      </defs>
      <ellipse cx="100" cy="190" rx="42" ry="7" fill="rgba(0,0,0,0.45)"/>
      <circle cx="100" cy="118" r="62" fill="url(#${u}glow)"/>
      <g class="char-rig wobble">
        <path d="M100 66 C126 66 143 96 143 124 C143 156 124 176 100 176
          C76 176 57 156 57 124 C57 96 74 66 100 66 Z" fill="url(#${u}orb)" stroke="#070609" stroke-width="2.5"/>
        <g stroke="#e63946" stroke-width="2" fill="none" stroke-linecap="round" opacity="0.85">
          <path d="M96 78 l-7 16 l11 7 l-9 18 l12 5"/>
          <path d="M120 96 l-9 10 l6 9 l-11 14"/>
          <path d="M78 120 l9 6 l-5 12"/>
        </g>
        <ellipse cx="83" cy="98" rx="9" ry="14" fill="#ffffff" opacity="0.12" transform="rotate(-18 83 98)"/>
        <path d="M100 66 q14 2 22 12 q-12 -2 -22 -4 Z" fill="#4a4160" opacity="0.5"/>
      </g>
      <g stroke="#e63946" stroke-width="1.6" fill="none" opacity="0.55" stroke-linecap="round">
        <path d="M62 96 q-12 -6 -18 2" class="qi-wisp"/>
        <path d="M140 132 q14 4 16 -4" class="qi-wisp"/>
      </g>
      <g class="fx-layer">
        <g class="fx fx-1"><circle cx="148" cy="92" r="2.2" fill="#e63946" opacity="0.9"/></g>
        <g class="fx fx-2"><circle cx="56" cy="120" r="1.8" fill="#e8c66a" opacity="0.8"/></g>
      </g>
    </svg>`;
  }
  if (sp.key === "red_dragon") {
    return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-egg mood-${cfg.cls}" role="img"
      aria-label="${sp.name} 알">
      <defs>
        <radialGradient id="${u}egg" cx="36%" cy="28%" r="74%">
          <stop offset="0%" stop-color="#ff9a4d"/><stop offset="48%" stop-color="#c2291b"/><stop offset="100%" stop-color="#5c0f0a"/>
        </radialGradient>
        <radialGradient id="${u}heat" cx="50%" cy="70%" r="60%">
          <stop offset="0%" stop-color="rgba(255,138,61,0.55)"/><stop offset="100%" stop-color="rgba(255,138,61,0)"/>
        </radialGradient>
      </defs>
      <ellipse cx="100" cy="190" rx="44" ry="8" fill="rgba(0,0,0,0.5)"/>
      <ellipse cx="100" cy="150" rx="66" ry="30" fill="url(#${u}heat)"/>
      <g class="char-rig wobble">
        <path d="M100 64 C128 64 146 96 146 126 C146 158 126 178 100 178
          C74 178 54 158 54 126 C54 96 72 64 100 64 Z" fill="url(#${u}egg)" stroke="#3d0706" stroke-width="2.5"/>
        <g stroke="#ffd257" stroke-width="2.4" fill="none" stroke-linecap="round" opacity="0.95" class="egg-lava">
          <path d="M88 72 l-6 18 l12 6 l-8 16 l10 8"/>
          <path d="M116 88 l-8 10 l7 10 l-12 14"/>
          <path d="M74 128 l10 4 l-6 14"/>
        </g>
        <g fill="#5c0f0a" opacity="0.75">
          <circle cx="86" cy="106" r="4.5"/><circle cx="118" cy="132" r="3.6"/><circle cx="106" cy="92" r="2.8"/>
        </g>
        <ellipse cx="82" cy="96" rx="10" ry="15" fill="#ffffff" opacity="0.18" transform="rotate(-18 82 96)"/>
      </g>
      <g class="fx-layer">
        <g class="fx fx-1"><path d="M150 84 c-3 6 0 12 4 12 c4 0 6 -6 3 -12 c-1 4 -4 2 -7 0 Z" fill="#ff8a3d"/></g>
        <g class="fx fx-2"><circle cx="54" cy="112" r="2.2" fill="#ffd257"/></g>
        <g class="fx fx-3"><circle cx="148" cy="128" r="1.8" fill="#ff5b2e"/></g>
      </g>
    </svg>`;
  }
  // 고양이 알 — 살구빛에 발도장
  return `<svg viewBox="0 0 200 200" class="char-svg sp-${sp.key} st-egg mood-${cfg.cls}" role="img"
    aria-label="${sp.name} 알">
    <ellipse cx="100" cy="188" rx="36" ry="7" fill="rgba(0,0,0,0.3)"/>
    <g class="char-rig wobble">
      <path d="M100 62 C128 62 146 94 146 124 C146 156 126 176 100 176
        C74 176 54 156 54 124 C54 94 74 62 100 62 Z"
        fill="#ffe6bf" stroke="#cf9f61" stroke-width="3"/>
      <ellipse cx="82" cy="96" rx="10" ry="15" fill="#ffffff" opacity="0.5" transform="rotate(-18 82 96)"/>
      <g fill="#dcb47c">
        <g transform="translate(84 112)">
          <ellipse cx="0" cy="2" rx="6" ry="5"/>
          <ellipse cx="-7" cy="-5" rx="2.6" ry="3"/>
          <ellipse cx="0" cy="-7" rx="2.6" ry="3.2"/>
          <ellipse cx="7" cy="-5" rx="2.6" ry="3"/>
        </g>
        <g transform="translate(116 138) rotate(18)">
          <ellipse cx="0" cy="2" rx="5" ry="4.2"/>
          <ellipse cx="-6" cy="-4" rx="2.2" ry="2.6"/>
          <ellipse cx="0" cy="-6" rx="2.2" ry="2.8"/>
          <ellipse cx="6" cy="-4" rx="2.2" ry="2.6"/>
        </g>
      </g>
      <path d="M116 152 l8 6 -5 6 7 5" fill="none" stroke="#cf9f61" stroke-width="2.2"
        stroke-linecap="round" stroke-linejoin="round" opacity="0.7"/>
    </g>
    <g class="fx-layer">
      <g class="fx fx-1"><path d="M150 92 L153.4 99.4 L161 103 L153.4 106.6 L150 114 L146.6 106.6 L139 103 L146.6 99.4 Z" fill="#f2d18a"/></g>
      <g class="fx fx-2"><circle cx="52" cy="108" r="3" fill="#ffffff" opacity="0.7"/></g>
    </g>
  </svg>`;
}

/* ------------------------------------------------------------------ 조립 */
function charSVG(speciesKey, stageKey, moodKey) {
  const sp = SPECIES_ART[speciesKey] || SPECIES_ART.gwangma;
  const stage = STAGE_KEYS.includes(stageKey) ? stageKey : "egg";
  let mood = MOOD_ALIAS[moodKey] || moodKey;
  if (!MOODS[mood]) mood = "calm";
  if (stage === "egg") return eggArt(sp, mood);
  if (sp.key === "gwangma") return humanSVG(sp, stage, mood);
  if (sp.key === "red_dragon") return dragonSVG(sp, stage, mood);
  return catSVG(sp, stage, mood);
}

/* 고르기 pill 에 쓰는 작은 얼굴 */
function miniFace(speciesKey) {
  const sp = SPECIES_ART[speciesKey] || SPECIES_ART.gwangma;
  if (sp.key === "cat") {
    const look = { r: 30, hx: 50, hy: 54, brx: 18, bry: 14, by: 96 };
    return `<svg viewBox="2 -6 96 94" class="mini-face" aria-hidden="true">
      ${catEars(sp, look)}
      <ellipse cx="50" cy="54" rx="${30}" ry="${30 * 0.96}" fill="${sp.fur}" stroke="${sp.line}" stroke-width="2.4"/>
      ${catSnout(sp, look)}
      ${catEyes(sp, look, "calm")}
      ${catMouth(sp, look, "calm")}
    </svg>`;
  }
  if (sp.key === "red_dragon") {
    const L = { hr: 24, hy: 55, horn: 12, spikes: 2 };
    return `<svg viewBox="4 -6 92 92" class="mini-face" aria-hidden="true">
      ${dragonHead(sp, { ...L, hx: 50 }, "calm")}
    </svg>`;
  }
  const L = { hr: 24, hy: 56, hx: 50, hair: "flow", sw: 16, robe: 20 };
  return `<svg viewBox="6 -4 88 92" class="mini-face" aria-hidden="true">
    ${humanHairBack(sp, L)}
    ${humanFace(sp, L, "normal")}
    ${humanHairFront(sp, L, "normal")}
  </svg>`;
}

window.DKCharacters = { SPECIES_ART, STAGE_KEYS, THEMES, charSVG, miniFace };
})();
