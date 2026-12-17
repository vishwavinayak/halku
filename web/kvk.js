/* global L */
import { call, degrees, h, languageButton, nightLine, pick, placeName } from "./lib.js";

const root = document.querySelector("#kvk");
const REPLAY = "2023-01-16-replay";
const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
const chosen = () => new URLSearchParams(location.search).get("night") || today();
const LEVELS = { HIGH: pick("पाला संभव", "Frost possible"), LOW: pick("खतरा कम", "Low risk"), UNKNOWN: pick("जाँच नहीं हुई", "Could not check") };
const longDate = (run) => new Intl.DateTimeFormat(pick("hi-IN", "en-IN"), { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(run.slice(0, 10)));

const title = h("h1", {}), summary = h("p", { class: "summary", role: "status" }), rows = h("tbody", {}), map = h("div", { class: "map" });
const choice = (night, text) => h("button", { class: "btn btn--small", "data-night": night, onclick: () => {
  const url = new URL(location.href);
  if (night === today()) url.searchParams.delete("night"); else url.searchParams.set("night", night);
  history.pushState(null, "", url);
  last = "";
  load();
} }, text);
const column = (text, number) => h("th", { scope: "col", class: number && "number" }, text);

root.replaceChildren(
  h("header", { class: "bar" }, h("p", { class: "wordmark" }, pick("पाला अलर्ट, KVK", "Pala Alert for KVK staff")),
    h("div", { class: "tools" }, choice(today(), pick("आज रात", "Tonight")), choice(REPLAY, pick("अभ्यास: 16 जनवरी 2023", "Replay: 16 January 2023")), languageButton())),
  h("div", {}, title, summary),
  h("div", { class: "board" },
    h("div", { class: "sheet", tabindex: 0, role: "region", "aria-label": pick("जगहों की सूची", "Town list") }, h("table", {},
      h("thead", {}, h("tr", {}, column(pick("जगह", "Town")), column(pick("खतरा", "Risk")), column(pick("हवा का तापमान, शाम 6 से सुबह 8", "Air temperature, 6 PM to 8 AM")),
        column(pick("चेतावनी", "Alerted"), true), column(pick("सिंचाई करेंगे", "Will irrigate"), true), column(pick("मदद चाहिए", "Want help"), true), column(pick("जवाब नहीं", "No reply"), true))), rows)), map));

let leaflet = null, pins = null, last = "";
function drawMap(villages) {
  if (!window.L) return;
  if (!leaflet) {
    leaflet = L.map(map, { scrollWheelZoom: false, minZoom: 6, maxZoom: 9, maxBounds: [[25.5, 72.5], [31.5, 79.5]] });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap contributors" }).addTo(leaflet);
    leaflet.fitBounds(villages.map((v) => [v.lat, v.lon]), { padding: [40, 40] });
    pins = L.layerGroup().addTo(leaflet);
    const fit = () => leaflet.invalidateSize().fitBounds(villages.map((v) => [v.lat, v.lon]), { padding: [40, 40] });
    new ResizeObserver(fit).observe(map);
  }
  pins.clearLayers();
  for (const village of villages) {
    const low = village.low_c == null ? "?" : degrees(village.low_c);
    L.marker([village.lat, village.lon], { title: `${placeName(village)}, ${LEVELS[village.level] ?? pick("बाकी", "not checked")}`,
      icon: L.divIcon({ className: `pin level--${village.level ?? "UNKNOWN"}`, html: low, iconSize: [58, 34] }) }).addTo(pins);
  }
}
function drawRow(village) {
  const { alerts } = village, checked = village.hourly_c, all = Object.values(alerts).reduce((a, b) => a + b, 0);
  const count = (n) => h("td", { class: "number" }, all ? n : "");
  return h("tr", {},
    h("th", { scope: "row" }, h("strong", {}, placeName(village)), h("span", {}, pick(`${village.farmers} किसान जुड़े`, `${village.farmers} enrolled`))),
    h("td", {}, h("span", { class: `level level--${village.level ?? "UNKNOWN"}` }, LEVELS[village.level] ?? pick("बाकी", "Not yet"))),
    h("td", {}, checked && h("div", { class: "night-cell" }, h("strong", {}, degrees(village.low_c)), nightLine(checked, { labels: false }))),
    count(all), count(alerts.YES), count(alerts.HELP), count(alerts.SENT + alerts.QUEUED + alerts.UNDELIVERED));
}
async function load() {
  const run = chosen();
  for (const button of root.querySelectorAll("[data-night]")) button.setAttribute("aria-pressed", button.dataset.night === run);
  title.textContent = run.endsWith("-replay") ? pick(`अभ्यास: ${longDate(run)} की रात`, `Replay of the night of ${longDate(run)}`) : pick(`${longDate(run)} की रात`, `Night of ${longDate(run)}`);
  try {
    const { villages } = await call("GET", `/nights/${run}`);
    if (run !== chosen()) return;
    const likely = villages.filter((v) => v.level === "HIGH").length, checked = villages.some((v) => v.level);
    summary.textContent = !checked ? pick("जाँच रोज़ शाम 5 बजे होती है।", "Towns are checked every day at 5 PM.")
      : pick(`${villages.length} में से ${likely} जगहों पर पाला संभव`, `Frost possible in ${likely} of ${villages.length} towns`);
    const now = JSON.stringify(villages);
    if (now === last) return;
    last = now;
    rows.replaceChildren(...villages.map(drawRow));
    drawMap(villages);
  } catch (error) {
    console.error(error);
    summary.textContent = pick("जानकारी नहीं मिली। फिर कोशिश हो रही है।", "Could not load this night. Trying again.");
  }
}
rows.append(h("tr", {}, h("td", { colspan: 7 }, h("div", { class: "skeleton" }))));
addEventListener("popstate", () => { last = ""; load(); });
addEventListener("load", load);
if (document.readyState === "complete") load();
// Only refresh while someone is looking, so an open tab costs nothing.
setInterval(() => { if (!document.hidden) load(); }, 5000);
