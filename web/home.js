import { h, icon } from "./lib.js";

document.documentElement.lang = "en";
const $ = (id) => document.getElementById(id);
const churu = new URLSearchParams(location.search).get("town") === "churu";
const night = await (await fetch(churu ? "/night.json" : "/alwar.json")).json();
const still = matchMedia("(prefers-reduced-motion: reduce)");
const show = (c) => `${c.toFixed(1)}°C`.replace("-", "−");

$(night.town.toLowerCase()).setAttribute("aria-current", "page");
const metric = (label, value, note) => h("div", {}, label, h("strong", {}, show(value)), note);
$("compare").append(metric("Raw forecast", night.forecast_low_c, churu ? "Alert" : "No alert"),
  metric("Halku", night.corrected_low_c, "Frost warning"),
  metric("Station low", night.station_low_c, "Recorded"));
$("caption").textContent = churu ? "Both estimates reached the 5°C alert threshold. The night was colder still."
  : "At a 5°C threshold, only Halku would have warned Alwar.";
$("plot").setAttribute("aria-label", night.town + " overnight temperatures, 16 January 2023");
/* The night, from 5 PM to 8:30 AM */
const START = Date.parse(`${night.night}T17:00`), HOURS = 15.5, TOP = 18, BOTTOM = -7;
const x = (time) => ((Date.parse(time) - START) / 36e5 / HOURS) * 100;
const y = (c) => ((TOP - c) / (TOP - BOTTOM)) * 100;
const line = (field) => night.hours.map((hour, i) => `${i ? "L" : "M"}${x(hour.time).toFixed(2)} ${y(hour[field]).toFixed(2)}`).join("");
const at = (node, left, top) => { node.style.left = `${left}%`; node.style.top = `${top}%`; return node; };
const svg = `<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
  <rect class="frost-zone" x="0" y="${y(4)}" width="100" height="${100 - y(4)}"/>
  <g class="drawn"><path class="line line--forecast" d="${line("forecast_c")}"/><path class="line line--ours" d="${line("corrected_c")}"/></g></svg>`;
const plot = $("plot");
plot.innerHTML = svg;
const dots = night.station.map((r) => at(h("span", { class: "dot" }), x(r.time), y(r.c)));
dots.forEach((dot, i) => { dot.dataset.at = x(night.station[i].time); });
const lowest = h("span", { class: "lowest" }, h("strong", {}, show(night.station_low_c)), " station low");
lowest.style.top = `${y(night.station_low_c)}%`;
const hand = h("span", { class: "hand" });
plot.append(at(h("span", { class: "zone-label" }, "Frost possible below 4°C"), 0, y(4)), ...dots, lowest, hand);
$("story").append(
  h("p", { class: "hours" }, ...[["5 PM", 0], ["9 PM", 4], ["1 AM", 8], ["5 AM", 12], ["8:30 AM", 15.5]].map(([text, hour]) => at(h("span", {}, text), (hour / HOURS) * 100, 0))),
  h("p", { class: "key" }, h("span", { class: "key-forecast" }, `Forecast, low ${show(night.forecast_low_c)}`), h("span", { class: "key-ours" }, `Halku, low ${show(night.corrected_low_c)}`), h("span", { class: "key-station" }, night.town + " weather station")));

/* The phone: the same alert, voice and words the app uses */
const WORDS = {
  en: { tag: "Practice", title: "Frost possible tonight in " + night.town, low: "lowest air temperature", hear: "Hear the message", stop: "Pause", todo: "If the soil is dry, water lightly before dark", yes: "I will water", saved: "Answer saved. Water before dark.", other: "हिन्दी" },
  hi: { tag: "अभ्यास", title: (churu ? "चूरू" : "अलवर") + " में आज रात पाला पड़ सकता है", low: "सबसे कम, हवा का तापमान", hear: "संदेश सुनें", stop: "रोकें", todo: "मिट्टी सूखी है तो अँधेरे से पहले हल्की सिंचाई करें", yes: "सिंचाई करूँगा", saved: "जवाब दर्ज हो गया। अँधेरे से पहले सिंचाई कर लें।", other: "English" },
};
let lang = "en", answered = false, voice = null;
function drawPhone() {
  const words = WORDS[lang];
  voice?.pause();
  voice = new Audio(`/voice/${night.town.toLowerCase()}-${lang}.mp3`);
  voice.preload = "none";
  const glyph = h("span", { class: "player-icon" }, icon("play")), label = h("span", {}, words.hear);
  const draw = () => { glyph.replaceChildren(icon(voice.paused ? "play" : "pause")); label.textContent = voice.paused ? words.hear : words.stop; };
  for (const name of ["play", "pause", "ended"]) voice.addEventListener(name, draw);
  $("phone").lang = lang;
  $("phone").replaceChildren(
    h("div", { class: "phone-bar" }, h("span", { class: "tag" }, words.tag),
      h("button", { class: "btn btn--small btn--night", lang: lang === "en" ? "hi" : "en", onclick: () => { lang = lang === "en" ? "hi" : "en"; drawPhone(); } }, words.other)),
    h("h2", {}, words.title),
    h("p", { class: "reading" }, h("span", { class: "figure" }, `${Math.round(night.corrected_low_c)}°C`), h("span", {}, words.low)),
    h("button", { class: "player", onclick: () => (voice.paused ? voice.play().catch(console.error) : voice.pause()) }, glyph, label),
    h("p", { class: "todo" }, words.todo),
    answered ? h("p", { class: "done", role: "status" }, icon("check"), words.saved)
      : h("button", { class: "btn btn--primary", onclick: () => { answered = true; drawPhone(); } }, icon("check"), words.yes));
}
drawPhone();

/* Playing the night. Each stop holds long enough to read. */
const ending = `The forecast said ${show(night.forecast_low_c)}. The station recorded ${show(night.station_low_c)}. Halku would have warned at 5 PM.`;
const STOPS = [
  { hour: 0, hold: 3600, ring: true, text: () => `5:00 PM. The forecast says ${show(night.forecast_low_c)}. Corrected for ${night.town}, ${show(night.corrected_low_c)}. Halku sends a warning.` },
  { hour: 0.5, hold: 2600, ring: () => !answered, text: () => (answered ? "5:30 PM. Answered, so there is no reminder." : "5:30 PM. No answer yet. One reminder sent.") },
  ...(churu ? [{ hour: 6.5, hold: 1600, text: () => `11:30 PM. The station reads ${show(night.station[1].c)}.` },
  { hour: 12.5, hold: 2000, text: () => `5:30 AM. The station reads ${show(night.station[3].c)}.` },
  ] : [{ hour: 12, hold: 1600, text: () => "5 AM. The corrected estimate is below the 5°C warning threshold." }]),
  { hour: HOURS, hold: 0, text: () => ending },
];
let run = 0;
function moveTo(hour) {
  const part = (hour / HOURS) * 100;
  plot.style.setProperty("--played", part);
  for (const dot of dots) dot.classList.toggle("is-hidden", Number(dot.dataset.at) > part + 0.1);
  $("compare").lastChild.classList.toggle("conceal", hour < HOURS);
  lowest.classList.toggle("is-hidden", hour < HOURS);
}
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const glide = (from, to, mine) => new Promise((done) => {
  const length = 500 + (to - from) * 420, began = performance.now();
  const frame = (now) => {
    if (mine !== run) return done();
    const part = Math.min(1, (now - began) / length);
    moveTo(from + (to - from) * part);
    if (part < 1) requestAnimationFrame(frame); else done();
  };
  requestAnimationFrame(frame);
});
$("play").addEventListener("click", async () => {
  const mine = ++run;
  answered = false;
  drawPhone();
  $("play").textContent = "Start again";
  moveTo(0);
  if (still.matches) { $("caption").textContent = ending; return moveTo(HOURS); }
  if (innerWidth < 960) $("story").scrollIntoView({ behavior: "smooth", block: "center" });
  plot.classList.add("is-playing");
  let hour = 0;
  for (const stop of STOPS) {
    await glide(hour, stop.hour, mine);
    if (mine !== run) return;
    hour = stop.hour;
    $("caption").textContent = stop.text();
    if (typeof stop.ring === "function" ? stop.ring() : stop.ring) {
      $("phone").classList.remove("is-ringing");
      void $("phone").offsetWidth;
      $("phone").classList.add("is-ringing");
      navigator.vibrate?.([200, 100, 200]);
    }
    await wait(stop.hold);
    if (mine !== run) return;
  }
  plot.classList.remove("is-playing");
});
