/* global L */
import { call, degrees, h, languageButton, nightLine, pick, placeName } from "./lib.js";

const root = document.querySelector("#kvk");
const REPLAY = "2023-01-16-replay";
const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
const chosen = () => new URLSearchParams(location.search).get("night") || today();
const LEVELS = { HIGH: pick("पाला संभव", "Frost possible"), LOW: pick("खतरा कम", "Low risk"), UNKNOWN: pick("जाँच नहीं हुई", "Could not check") };
const longDate = (run) => new Intl.DateTimeFormat(pick("hi-IN", "en-IN"), { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(run.slice(0, 10)));

const monitor = h("section", { class: "monitor" });
const observations = h("section", { class: "observations" });
const phases = {
  CHECK: pick("मौसम जाँच", "Check towns"), SEND: pick("चेतावनी", "Send alerts"),
  WAIT: pick("जवाब का इंतज़ार", "Wait for replies"), REMIND: pick("याद दिलाएँ", "Remind"),
  FOLLOWUP: pick("फिर इंतज़ार", "Wait again"), DONE: pick("सारांश भेजा", "Summary published"),
};
let deadline = 0;
function tick() {
  const clock = monitor.querySelector("time");
  if (!clock) return;
  const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
  clock.textContent = remaining ? Math.floor(remaining / 60) + ":" + String(remaining % 60).padStart(2, "0") : "…";
}
setInterval(tick, 1000);
function drawMonitor({ villages, workflow, local, replay }) {
  const total = (key) => villages.reduce((sum, v) => sum + v.alerts[key], 0);
  const metric = (n, label) => h("div", {}, h("strong", {}, String(n)), label);
  const stage = workflow.stage;
  deadline = Date.parse(workflow.at) + workflow.seconds * 1000;
  const run = local && replay && h("button", { disabled: Boolean(stage && stage !== "DONE"), class: "btn btn--primary btn--small", onclick: async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try {
      const response = await fetch(self.PALA_API + "/rehearse", { method: "POST", headers: { "X-Halku": "local" } });
      if (!response.ok) throw Error();
      await load();
    } catch { summary.textContent = pick("फिर कोशिश करें", "Could not start rehearsal. Try again."); }
    finally { button.disabled = false; }
  } }, pick("अभ्यास शुरू करें", "Run local rehearsal"));
  const source = local ? pick("स्थानीय अभ्यास · नकली सूचनाएँ", "Local rehearsal · simulated delivery") : "AWS Step Functions · DynamoDB";
  const time = stage && new Date(workflow.at).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" });
  monitor.replaceChildren(
    h("div", { class: "flow-head" }, h("strong", {}, source),
      stage ? h("span", {}, phases[stage], " · ", time, " IST ", workflow.seconds ? h("time") : null) :
        pick("शुरू नहीं हुआ", "Awaiting execution"), run),
    h("ol", {}, Object.entries(phases).map(([key, label], i) =>
      h("li", { class: key === stage ? "current" : "" }, label))),
    h("div", { class: "totals" },
      metric(total("SENT") + total("YES") + total("HELP") + total("ACK") + total("QUEUED") + total("UNDELIVERED"), pick("कुल", "Alerts")),
      metric(villages.filter(v => v.level && v.level !== "UNKNOWN").length + "/" + villages.length, pick("जाँचे", "Assessed")),
      total("ACK") ? metric(total("ACK"), pick("फ़ोन पर पुष्टि", "Phone ACK")) : null,
      metric(total("YES"), pick("सिंचाई करेंगे", "Will water")), metric(total("HELP"), pick("मदद", "Need help")),
      metric(total("SENT"), pick("जवाब बाकी", "Awaiting reply")), metric(total("QUEUED"), pick("कतार में", "Queued")),
      metric(total("UNDELIVERED"), pick("नहीं पहुँची", "Push failed")),
      metric(villages.reduce((n,v) => n + v.reminded, 0), pick("याद दिलाया", "Reminded"))),
    local && replay ? h("p", {}, pick("पहले किसान ऐप में जुड़ें। फिर अभ्यास शुरू करें।", "Enroll in the farmer app first, then start a rehearsal. Each wait lasts 15 seconds.")) : "");
  tick();
  observations.replaceChildren(h("h2", {}, pick("खेत से सुबह की रिपोर्ट", "Morning reports from farmers")),
    h("p", {}, pick("किसानों की रिपोर्ट · लाल नुकसान · नीला पाला · हरा पाला नहीं · धूसर अनिश्चित",
      "Farmer observations · Red for damage, blue for frost, green for no frost, grey for missing or uncertain reports.")),
    h("div", {}, villages.map(v => h("article", { class: reportClass(v) }, h("strong", {}, placeName(v)),
      h("p", {}, pick("पाला", "Frost"), " ", v.reports.YES, " · ", pick("नहीं", "None"), " ", v.reports.NO),
      h("p", {}, pick("अनिश्चित", "Unsure"), " ", v.reports.UNKNOWN, " · ", pick("नुकसान", "Damage"), " ", v.damage)))));
}
function reportClass(v) {
  return v.damage ? "damage" : v.reports.YES ? "frost" : v.reports.NO ? "clear" : "unknown";
}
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
  h("header", { class: "bar" }, h("p", { class: "wordmark" }, pick("हल्कू, KVK", "Halku for KVK staff")),
    h("div", { class: "tools" }, choice(today(), pick("आज रात", "Tonight")), choice(REPLAY, pick("अभ्यास: 16 जनवरी 2023", "Replay: 16 January 2023")), languageButton())),
  h("div", {}, title, summary), monitor,
  h("div", { class: "board" },
    h("div", { class: "sheet", tabindex: 0, role: "region", "aria-label": pick("जगहों की सूची", "Town list") }, h("table", {},
      h("thead", {}, h("tr", {}, column(pick("जगह", "Town")), column(pick("खतरा", "Risk")), column(pick("हवा का तापमान, शाम 6 से सुबह 8", "Air temperature, 6 PM to 8 AM")),
        column(pick("कुल", "Total"), true), column(pick("सिंचाई करेंगे", "Will irrigate"), true), column(pick("मदद चाहिए", "Want help"), true), column(pick("जवाब बाकी", "Pending"), true), column(pick("नहीं पहुँची", "Failed"), true))), rows)), map), observations);

let leaflet = null, pins = null, last = "";
function drawMap(villages) {
  if (!window.L) {
    map.textContent = pick("नक्शा उपलब्ध नहीं है।", "Map unavailable. Town data is in the table.");
    return;
  }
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
      icon: L.divIcon({ className: `pin level--${village.level ?? "UNKNOWN"} ${reportClass(village)}`, html: low, iconSize: [58, 34] }) }).addTo(pins);
  }
}
function drawRow(village) {
  const { alerts } = village, checked = village.hourly_c, all = Object.values(alerts).reduce((a, b) => a + b, 0);
  const count = (n) => h("td", { class: "number" }, all ? n : "");
  return h("tr", {},
    h("th", { scope: "row" }, h("strong", {}, placeName(village)), h("span", {}, pick(`${village.farmers} किसान जुड़े`, `${village.farmers} enrolled`))),
    h("td", {}, h("span", { class: `level level--${village.level ?? "UNKNOWN"}` }, LEVELS[village.level] ?? pick("बाकी", "Not yet"))),
    h("td", {}, checked && h("div", { class: "night-cell" }, h("strong", {}, degrees(village.low_c)), nightLine(checked, { labels: false }))),
    count(all), count(alerts.YES), count(alerts.HELP), count(alerts.SENT), count(alerts.UNDELIVERED));
}
async function load() {
  const run = chosen();
  if (monitor.dataset.run !== run) {
    monitor.dataset.run = run;
    monitor.replaceChildren();
    rows.replaceChildren();
    observations.replaceChildren();
    pins?.clearLayers();
    summary.textContent = pick("खुल रहा है…", "Loading…");
  }
  for (const button of root.querySelectorAll("[data-night]")) button.setAttribute("aria-pressed", button.dataset.night === run);
  title.textContent = run.endsWith("-replay") ? pick(`अभ्यास: ${longDate(run)} की रात`, `Replay of the night of ${longDate(run)}`) : pick(`${longDate(run)} की रात`, `Night of ${longDate(run)}`);
  try {
    const data = await call("GET", `/nights/${run}`);
    if (run !== chosen()) return;
    const { villages } = data;
    const unknown = villages.filter(v => v.level === "UNKNOWN").length;
    const likely = villages.filter((v) => v.level === "HIGH").length, checked = villages.some((v) => v.level);
    summary.textContent = !checked ? pick("जाँच रोज़ शाम 5 बजे होती है।", "Towns are checked every day at 5 PM.")
      : pick(`${villages.length} में से ${likely} जगहों पर पाला संभव`, `Frost possible in ${likely} of ${villages.length} towns`);
    if (unknown) summary.textContent += pick(" · जाँच नहीं हुई ", " · Could not check ") + unknown;
    const now = JSON.stringify(data);
    if (now === last) return;
    drawMonitor(data);
    last = now;
    rows.replaceChildren(...villages.map(drawRow));
    drawMap(villages);
  } catch (error) {
    console.error(error);
    summary.textContent = pick("जानकारी नहीं मिली। फिर कोशिश हो रही है।", "Could not load this night. Trying again.");
  }
}
rows.append(h("tr", {}, h("td", { colspan: 8 }, h("div", { class: "skeleton" }))));
addEventListener("popstate", () => { last = ""; load(); });
addEventListener("load", load);
if (document.readyState === "complete") load();
// Only refresh while someone is looking, so an open tab costs nothing.
setInterval(() => { if (!document.hidden) load(); }, 2500);
