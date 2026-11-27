import "./styles.css";
import { heatAt } from "../../brand/tokens.ts";

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function $<T extends HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`Missing element #${id}`);
  return el as T;
}

/* ---------- Hero: power the rig on ---------- */

const hero = document.querySelector<HTMLElement>(".hero")!;
const power = $<HTMLButtonElement>("power");
const rigTitle = $("rig-title");
const gpuVal = $("gpu-val");
const gpuBar = $("gpu-bar");
const vramVal = $("vram-val");
const vramBar = $("vram-bar");
const out = $<HTMLPreElement>("console-out");

const IDLE = { gpu: 4, vram: 0.6 };
const ON = { gpu: 94, vram: 6.8 };
const VRAM_TOTAL = 8;
const IDLE_TEXT = "Press the power button to wake your rig.";

/** Example output only. Lines are [className, text]. */
const BRIEF: Array<[string, string]> = [
  ["dim", "Local model loaded on GPU · offline"],
  ["", ""],
  ["", "News digest, 3 of 44 headlines matter:"],
  ["", "1. Spot ETF inflows for a third day; desks read it as steady demand."],
  ["", "2. Mid-cap L1 token unlock this week; watch added supply."],
  ["", "3. Funding rates back to neutral on majors after the weekend."],
  ["", ""],
  ["", "Sentiment"],
  ["up", "BTC 62/100  ▲ from 48"],
  ["down", "ETH 44/100  ▼ from 51"],
  ["", ""],
  ["", "Chart read, BTC 4h (your screenshot):"],
  ["", "Holding above the prior range high. The read flips if price closes back inside the range."],
];

let isOn = false;
let frame = 0;
let jitterTimer = 0;
let typingTimer = 0;
let current = { ...IDLE };

function paintMeters(gpu: number, vram: number): void {
  const g = Math.min(100, Math.max(0, gpu)) / 100;
  const v = vram / VRAM_TOTAL;
  gpuVal.textContent = String(Math.round(g * 100));
  vramVal.textContent = vram.toFixed(1);
  gpuBar.style.width = `${g * 100}%`;
  vramBar.style.width = `${v * 100}%`;
  // Keep the gradient anchored to the full track so a low bar stays cold.
  gpuBar.style.setProperty("--bar-span", `${100 / Math.max(g, 0.01)}%`);
  vramBar.style.setProperty("--bar-span", `${100 / Math.max(v, 0.01)}%`);
  gpuVal.parentElement!.style.color = g > 0.15 ? heatAt(0.45 + g * 0.45) : "";
}

function stopMeters(): void {
  cancelAnimationFrame(frame);
  window.clearTimeout(jitterTimer);
}

function animateTo(target: { gpu: number; vram: number }, ms: number): void {
  stopMeters();
  if (reducedMotion) {
    current = { ...target };
    paintMeters(current.gpu, current.vram);
    return;
  }
  const from = { ...current };
  const start = performance.now();
  const step = (now: number) => {
    const t = Math.min(1, (now - start) / ms);
    const e = 1 - Math.pow(1 - t, 3);
    current = {
      gpu: from.gpu + (target.gpu - from.gpu) * e,
      vram: from.vram + (target.vram - from.vram) * e,
    };
    paintMeters(current.gpu, current.vram);
    if (t < 1) {
      frame = requestAnimationFrame(step);
    } else if (isOn) {
      // Live wobble while the model is working.
      jitterTimer = window.setTimeout(() => {
        animateTo({ gpu: ON.gpu + (Math.random() - 0.5) * 8, vram: ON.vram + (Math.random() - 0.5) * 0.2 }, 500);
      }, 600);
    }
  };
  frame = requestAnimationFrame(step);
}

function renderLines(lines: Array<[string, string]>, partial?: string): void {
  out.replaceChildren();
  lines.forEach(([cls, text], i) => {
    const span = document.createElement("span");
    if (cls) span.className = cls;
    span.textContent = text;
    out.append(span);
    if (i < lines.length - 1 || partial !== undefined) out.append("\n");
  });
  if (partial !== undefined) {
    out.append(partial);
    const caret = document.createElement("span");
    caret.className = "caret";
    out.append(caret);
  }
}

function typeBrief(): void {
  window.clearTimeout(typingTimer);
  if (reducedMotion) {
    renderLines(BRIEF);
    return;
  }
  let line = 0;
  let char = 0;
  const tick = () => {
    if (!isOn) return;
    if (line >= BRIEF.length) {
      renderLines(BRIEF);
      return;
    }
    const text = BRIEF[line][1];
    char += 3;
    if (char >= text.length) {
      line += 1;
      char = 0;
      renderLines(BRIEF.slice(0, line), "");
    } else {
      renderLines(BRIEF.slice(0, line), text.slice(0, char));
    }
    typingTimer = window.setTimeout(tick, char === 0 ? 120 : 16);
  };
  renderLines([], "");
  typingTimer = window.setTimeout(tick, 500);
}

function setPower(on: boolean): void {
  isOn = on;
  hero.dataset.power = on ? "on" : "off";
  power.setAttribute("aria-pressed", String(on));
  power.setAttribute("aria-label", on ? "Turn maxio off" : "Turn maxio on");
  rigTitle.textContent = on ? "maxio running" : "Rig idle";
  animateTo(on ? ON : IDLE, on ? 1400 : 800);
  if (on) {
    typeBrief();
  } else {
    window.clearTimeout(typingTimer);
    out.textContent = IDLE_TEXT;
  }
}

power.addEventListener("click", () => setPower(!isOn));
paintMeters(IDLE.gpu, IDLE.vram);
// The one orchestrated moment: the rig wakes itself shortly after load.
window.setTimeout(() => {
  if (!isOn) setPower(true);
}, reducedMotion ? 0 : 1100);

/* ---------- Will my rig run it? ---------- */

interface Tier {
  gb: number;
  label: string;
  level: string;
  fit: number;
  text: string;
}

const TIERS: Tier[] = [
  { gb: 6, label: "6 GB", level: "Basics", fit: 0.35, text: "Small 3 to 4B models. News digests and sentiment run well. Chart reading works with a compact vision model, a bit slower." },
  { gb: 8, label: "8 GB", level: "Everything in v1", fit: 0.55, text: "7 to 8B models, compressed to 4-bit. News, sentiment and chart reads all run on the card." },
  { gb: 12, label: "12 GB", level: "Roomier", fit: 0.7, text: "Same models with a longer memory, so maxio can digest a full day of headlines in one pass." },
  { gb: 16, label: "16 GB", level: "Sharper", fit: 0.85, text: "12 to 14B models. Noticeably sharper chart reads and better reasoning about news." },
  { gb: 24, label: "24 GB+", level: "Maxed out", fit: 1, text: "Larger models and long context, with room to run several jobs at once." },
];

const picker = $("vram-picker");
const fitLabel = $("fit-label");
const fitLevel = $("fit-level");
const fitBar = $("fit-bar");
const fitText = $("fit-text");

function selectTier(tier: Tier, focus = false): void {
  picker.querySelectorAll<HTMLButtonElement>("button").forEach((b) => {
    const on = Number(b.dataset.gb) === tier.gb;
    b.setAttribute("aria-checked", String(on));
    b.tabIndex = on ? 0 : -1;
    if (on && focus) b.focus();
  });
  fitLabel.textContent = tier.label;
  fitLevel.textContent = tier.level;
  fitLevel.style.color = heatAt(0.35 + tier.fit * 0.55);
  fitText.textContent = tier.text;
  fitBar.style.width = `${tier.fit * 100}%`;
  fitBar.style.setProperty("--bar-span", `${100 / tier.fit}%`);
}

TIERS.forEach((tier, i) => {
  const b = document.createElement("button");
  b.type = "button";
  b.setAttribute("role", "radio");
  b.dataset.gb = String(tier.gb);
  b.textContent = tier.label;
  b.addEventListener("click", () => selectTier(tier));
  b.addEventListener("keydown", (e) => {
    const d = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    selectTier(TIERS[(i + d + TIERS.length) % TIERS.length], true);
  });
  picker.append(b);
});
selectTier(TIERS[1]);

/* ---------- Waitlist ---------- */

const form = $<HTMLFormElement>("waitlist-form");
const email = $<HTMLInputElement>("email");
const note = $("form-note");
const endpoint = import.meta.env.VITE_WAITLIST_URL as string | undefined;

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  note.classList.remove("is-error");
  if (!email.checkValidity()) {
    note.classList.add("is-error");
    note.textContent = "Enter an email address like name@example.com.";
    email.focus();
    return;
  }
  if (!endpoint) {
    note.textContent = "The waitlist opens soon. Nothing was sent yet, so check back in a few days.";
    return;
  }
  try {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: email.value.trim() }),
    });
    if (!res.ok) throw new Error(String(res.status));
    note.textContent = "You're on the list. We'll email you when maxio is ready.";
    form.reset();
  } catch {
    note.classList.add("is-error");
    note.textContent = "Couldn't reach the waitlist. Check your connection and try again.";
  }
});
