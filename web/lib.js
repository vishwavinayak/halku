import "./config.js";

/* Language. A link can choose it with ?lang=en, which is then remembered and dropped from the address. */
const address = new URL(location.href), asked = address.searchParams.get("lang");
if (asked) {
  localStorage.setItem("lang", asked);
  address.searchParams.delete("lang");
  history.replaceState(null, "", address);
}
export const lang = localStorage.getItem("lang") === "en" ? "en" : "hi";
document.documentElement.lang = lang;
export const pick = (hi, en) => (lang === "hi" ? hi : en);
export function languageButton(save = () => {}) {
  return h("button", { class: "btn btn--small", lang: pick("en", "hi"), onclick: async () => {
    const next = pick("en", "hi");
    localStorage.setItem("lang", next);
    await Promise.resolve(save(next)).catch(console.error);
    location.reload();
  } }, pick("English", "हिन्दी"));
}

/* DOM: text always goes in as text, never as HTML */
export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === false || value == null) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat().filter((child) => child != null && child !== false));
  return node;
}
function s(tag, props, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(props)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}
const ICONS = {
  play: "M7 4.5v15l12.5-7.5z",
  pause: "M6 4.5h4v15H6zM14 4.5h4v15h-4z",
  phone: "M6.6 3 9.4 3l1.6 4.4-2 1.7a12 12 0 0 0 5.9 5.9l1.7-2L21 14.6v2.8A3 3 0 0 1 18 20.5C10 20 4 14 3.5 6A3 3 0 0 1 6.6 3z",
  check: "m4.2 12.6 2-2 3.8 3.8 7.8-7.8 2 2-9.8 9.8z",
};
export const icon = (name) =>
  s("svg", { viewBox: "0 0 24 24", class: "icon", "aria-hidden": "true" }, s("path", { d: ICONS[name] }));

/* Requests */
export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
export async function call(method, path, { key, body } = {}) {
  const headers = {};
  if (key) headers.authorization = `Bearer ${key}`;
  if (body) headers["content-type"] = "application/json";
  const response = await fetch(self.PALA_API + path, { method, headers, body: body && JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(response.status, data.error || `HTTP ${response.status}`);
  return data;
}

/* Words shared by both screens */
export const placeName = (village) => pick(village.name_hi, village.name);
export const degrees = (value) => `${Math.round(value) || 0}°C`.replace("-", "−");
export const CROPS = {
  mustard: pick("सरसों", "Mustard"), potato: pick("आलू", "Potato"),
  chickpea: pick("चना", "Chickpea"), vegetables: pick("सब्ज़ियाँ", "Vegetables"),
};
export const clock = (iso) =>
  new Intl.DateTimeFormat(pick("hi-IN", "en-IN"), { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" })
    .format(new Date(iso));

/* The night line: air temperature from 6 PM to 8 AM. Below 4°C in the air, frost can form on leaves, so that part is filled. */
export const FROST_AIR = 4;
let lines = 0;
export function nightLine(hourly, { labels = true } = {}) {
  const top = Math.max(8, ...hourly) + 1, bottom = Math.min(0, ...hourly) - 1;
  const x = (i) => (i / (hourly.length - 1)) * 300;
  const y = (t) => ((top - t) / (top - bottom)) * 100;
  const path = hourly.map((t, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(t).toFixed(1)}`).join("");
  const mark = y(FROST_AIR), id = `below${lines++}`, low = Math.min(...hourly);
  const chart = s("svg", { viewBox: "0 0 300 100", preserveAspectRatio: "none", class: "night-chart", "aria-hidden": "true" },
    s("defs", {}, s("clipPath", { id }, s("rect", { x: 0, y: mark, width: 300, height: Math.max(0, 100 - mark) }))),
    s("path", { d: `${path}L300 ${mark}L0 ${mark}Z`, class: "night-below", "clip-path": `url(#${id})` }),
    s("line", { x1: 0, x2: 300, y1: mark, y2: mark, class: "night-mark" }),
    s("path", { d: path, class: "night-temp" }));
  const spoken = pick(`रात में हवा का सबसे कम तापमान ${degrees(low)}`, `Lowest air temperature tonight ${degrees(low)}`);
  const plot = h("div", { class: "night-plot" }, chart);
  if (labels) {
    const label = h("span", { class: "night-mark-label" }, pick("4° से नीचे पाला संभव", "Frost possible below 4°"));
    label.style.setProperty("--at", `${mark}%`);
    plot.append(label);
  }
  return h("figure", { class: "night", role: "img", "aria-label": spoken }, plot,
    labels && h("figcaption", { class: "night-hours" },
      ...[pick("शाम 6", "6 PM"), pick("रात 1", "1 AM"), pick("सुबह 8", "8 AM")].map((text) => h("span", {}, text))));
}
