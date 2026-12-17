import "./key.js";
import { ApiError, CROPS, call, clock, degrees, h, icon, languageButton, lang, nightLine, pick, placeName } from "./lib.js";

const KISAN_CALL_CENTRE = "1800-180-1551";
const screen = document.querySelector("#app");
let key = null, config = null, me = null, audio = null, installPrompt = null;

const isIos = /iphone|ipad/i.test(navigator.userAgent);
const isInstalled = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
const canNotify = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

function show(className, ...children) {
  audio?.pause();
  audio = null;
  screen.className = className;
  screen.replaceChildren(...children.flat().filter(Boolean));
  scrollTo(0, 0);
}
const languageSwitch = () => languageButton((next) => key && call("PUT", "/me/language", { key, body: { lang: next } }));
const header = () => h("header", { class: "bar" }, h("p", { class: "wordmark" }, pick("पाला अलर्ट", "Pala Alert")), languageSwitch());

/* Run an action from a button: block double taps, and say so if it fails. */
async function press(button, action, busyText) {
  const old = button.parentElement.querySelector(".problem");
  old?.remove();
  const label = [...button.childNodes];
  button.disabled = true;
  if (busyText) button.replaceChildren(busyText);
  try { await action(); } catch (error) {
    console.error(error);
    if (error.status === 401) return signedOut();
    const text = error instanceof ApiError && error.status === 429
      ? pick("थोड़ा रुककर फिर दबाएँ।", "Wait a few seconds, then try again.")
      : error.friendly || pick("नहीं हो पाया। नेटवर्क देखकर फिर कोशिश करें।", "That did not work. Check your connection and try again.");
    button.after(h("p", { class: "problem", role: "alert" }, text));
  } finally {
    button.disabled = false;
    if (busyText) button.replaceChildren(...label);
  }
}
async function signedOut() {
  await palaKey.clear();
  key = me = null;
  location.hash = "";
  chooseVillage();
}

/* Sign-up */
function chooseVillage() {
  show("page", header(),
    h("h1", {}, pick("आपका खेत कहाँ है?", "Where is your field?")),
    h("p", { class: "lead" }, pick("पाला पड़ने से पहले हम आपको बोलकर बताएँगे।", "We speak a warning before frost reaches your crop.")),
    h("ul", { class: "rows" }, Object.entries(config.villages).map(([id, village]) =>
      h("li", {}, h("button", { class: "row", onclick: () => chooseCrop(id) },
        h("span", { class: "row-name" }, placeName(village)), h("span", { class: "row-note" }, village.district))))));
}
function chooseCrop(village_id) {
  const save = (crop) => async () => {
    const body = { village_id, crop };
    if (key) await call("PUT", "/me", { key, body });
    else {
      key = (await call("POST", "/farmers", { body: { ...body, lang } })).key;
      await palaKey.set(key);
    }
    await refresh();
    if (me.notifications) home(); else askForNotifications();
  };
  show("page", header(),
    h("h1", {}, pick("खेत में क्या लगा है?", "What is growing?")),
    h("div", { class: "crops" }, Object.entries(CROPS).map(([crop, name]) =>
      h("button", { class: `crop crop--${crop}`, onclick: (e) => press(e.currentTarget, save(crop)) }, name))),
    h("button", { class: "btn btn--quiet", onclick: chooseVillage }, pick("गाँव बदलें", "Change village")));
}

/* Notifications */
async function turnOnNotifications() {
  if (await Notification.requestPermission() !== "granted") {
    const error = new Error("denied");
    error.friendly = pick("फ़ोन ने सूचना रोक दी है। ब्राउज़र की सेटिंग में इसे चालू करें।", "Notifications are blocked. Turn them on in your browser settings.");
    throw error;
  }
  const worker = await navigator.serviceWorker.ready;
  const subscription = await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: config.push_key });
  await call("PUT", "/me/notifications", { key, body: { endpoint: subscription.endpoint } });
  await refresh();
}
function askForNotifications() {
  const later = h("button", { class: "btn btn--quiet", onclick: home }, pick("अभी नहीं", "Not now"));
  if (!canNotify || (isIos && !isInstalled)) {
    return show("page", header(),
      h("h1", {}, pick("इसे फ़ोन में जोड़ें", "Add this to your phone")),
      h("p", { class: "lead" }, isIos
        ? pick("नीचे Share दबाएँ, फिर Add to Home Screen चुनें। ऐप को वहीं से खोलें।", "Tap Share, then Add to Home Screen. Open the app from there.")
        : pick("चेतावनी पाने के लिए इसे Android फ़ोन के Chrome में खोलें।", "To receive alerts, open this in Chrome on an Android phone.")),
      h("button", { class: "btn btn--primary", onclick: home }, pick("आगे बढ़ें", "Continue")));
  }
  show("page", header(),
    h("h1", {}, pick("पाले की चेतावनी फ़ोन पर पाएँ", "Get frost alerts on this phone")),
    h("p", { class: "lead" }, pick("खतरे वाली शाम को फ़ोन बजेगा। आगे Allow दबाएँ।", "Your phone will buzz on the evening of a frost. Tap Allow next.")),
    h("button", { class: "btn btn--primary btn--big", onclick: (e) => press(e.currentTarget, async () => { await turnOnNotifications(); home(); }, pick("चालू हो रही है…", "Turning on…")) },
      pick("चेतावनी चालू करें", "Turn on alerts")), later);
}

/* Home */
const LEVELS = {
  LOW: pick("आज रात पाले का खतरा कम", "Low frost risk tonight"),
  MEDIUM: pick("आज रात ठंड ज़्यादा है", "A very cold night"),
  HIGH: pick("आज रात पाला पड़ सकता है", "Frost likely tonight"),
  UNKNOWN: pick("अभी जानकारी नहीं मिली", "No forecast right now"),
};
async function refresh() { me = await call("GET", "/me", { key }); }

function tonightPanel() {
  const { tonight } = me;
  if (tonight.level === "UNKNOWN") {
    return h("section", { class: "tonight tonight--UNKNOWN" }, h("h1", {}, LEVELS.UNKNOWN),
      h("p", {}, pick("इसका मतलब यह नहीं कि पाला नहीं पड़ेगा।", "This does not mean there is no frost.")),
      h("button", { class: "btn", onclick: (e) => press(e.currentTarget, async () => { await refresh(); home(); }) }, pick("फिर देखें", "Check again")));
  }
  return h("section", { class: `tonight tonight--${tonight.level}` }, h("h1", {}, LEVELS[tonight.level]),
    h("p", { class: "reading" }, h("span", { class: "figure" }, degrees(tonight.min_ground_c)), h("span", {}, pick("ज़मीन के पास सबसे कम", "lowest at the ground"))),
    nightLine(tonight.hourly_ground_c),
    h("p", { class: "note" }, tonight.final
      ? pick("शाम 5 बजे की जाँच", "Checked at 5 PM")
      : pick("अभी का अनुमान। शाम 5 बजे फिर जाँच होगी।", "Early estimate. Checked again at 5 PM.")));
}
function home() {
  if (location.hash) history.replaceState(null, "", "/");
  const waiting = me.alert && !["YES", "HELP"].includes(me.alert.status);
  const practise = async () => {
    const { notified } = await call("POST", "/me/practice", { key });
    await refresh();
    if (!notified) return openAlert();
    home();
    document.querySelector(".practice").append(h("p", { class: "note", role: "status" }, pick("भेज दी। फ़ोन पर आई सूचना दबाएँ।", "Sent. Tap the notification on your phone.")));
  };
  show("page", header(),
    waiting && h("button", { class: "btn btn--alert btn--big", onclick: openAlert }, icon("play"),
      me.alert.practice ? pick("अभ्यास चेतावनी सुनें", "Hear the practice alert") : pick("चेतावनी सुनें", "Hear the alert")),
    tonightPanel(),
    h("div", { class: "field-line" }, h("p", {}, h("strong", {}, placeName(me.village)), h("span", {}, CROPS[me.crop])),
      h("button", { class: "btn btn--small", onclick: chooseVillage }, pick("बदलें", "Change"))),
    !me.notifications && h("button", { class: "btn btn--primary btn--big", onclick: askForNotifications }, pick("चेतावनी चालू करें", "Turn on alerts")),
    installPrompt && h("button", { class: "btn", onclick: () => { installPrompt.prompt(); installPrompt = null; } }, pick("फ़ोन में ऐप जोड़ें", "Add app to phone")),
    h("section", { class: "practice" }, h("h2", {}, pick("एक बार आज़माएँ", "Try it once")),
      h("p", {}, pick("14 दिसंबर 2024 की असली पाले वाली रात की चेतावनी इस फ़ोन पर भेजें।", "Send this phone the alert for a real frost night, 14 December 2024.")),
      h("button", { class: "btn", onclick: (e) => press(e.currentTarget, practise, pick("भेज रहे हैं…", "Sending…")) }, pick("अभ्यास चेतावनी भेजें", "Send a practice alert"))),
    h("button", { class: "btn btn--quiet", onclick: (e) => leave(e.currentTarget) }, pick("चेतावनी बंद करें", "Stop alerts")));
}
function leave(button) {
  button.replaceWith(h("div", { class: "confirm" }, h("p", {}, pick("बंद करें? फिर चेतावनी नहीं आएगी।", "Stop? You will get no more alerts.")),
    h("button", { class: "btn", onclick: (e) => press(e.currentTarget, async () => {
      const worker = await navigator.serviceWorker?.getRegistration();
      await call("DELETE", "/me", { key });
      await (await worker?.pushManager?.getSubscription())?.unsubscribe();
      await signedOut();
    }) }, pick("हाँ, बंद करें", "Yes, stop")),
    h("button", { class: "btn", onclick: home }, pick("नहीं", "No"))));
}

/* The alert */
function openAlert() {
  const { alert } = me;
  if (!alert) return home();
  history.replaceState(null, "", "#alert");
  show("page alarm",
    h("header", { class: "bar" },
      h("p", { class: alert.practice ? "tag" : "wordmark" }, alert.practice
        ? pick(`अभ्यास: ${nightName(alert.run_id)} की रात`, `Practice: night of ${nightName(alert.run_id)}`)
        : pick("पाला अलर्ट", "Pala Alert")),
      h("div", { class: "bar-tools" }, languageSwitch(), h("button", { class: "btn btn--small", onclick: home }, pick("बंद करें", "Close")))),
    h("h1", {}, pick(`${placeName(alert.village)} में आज रात पाला पड़ सकता है`, `Frost likely tonight in ${placeName(alert.village)}`)),
    h("p", { class: "reading" }, h("span", { class: "figure" }, degrees(alert.risk.field_low_c)), h("span", {}, pick("ज़मीन के पास", "near the ground"))),
    nightLine(alert.risk.hourly_ground_c),
    player(alert.audio_url),
    h("ol", { class: "steps" }, h("li", {}, pick("आज शाम हल्की सिंचाई करें", "Irrigate lightly this evening")),
      h("li", {}, pick("आधी रात के बाद मेड़ पर धुआँ करें", "Make smoke along the field edge after midnight"))),
    h("div", { class: "answers", "aria-live": "polite" }, answers(alert)));
}
function nightName(run_id) {
  const [year, month, day] = run_id.split("-").map(Number);
  return new Intl.DateTimeFormat(`${lang}-IN`, { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(Date.UTC(year, month - 1, day));
}
function player(url) {
  const bar = h("span", { class: "progress" }), label = h("span", {}, pick("संदेश सुनें", "Hear the message"));
  const glyph = h("span", { class: "player-icon" }, icon("play"));
  const button = h("button", { class: "player" }, glyph, label, bar);
  const sound = new Audio(url);
  audio = sound;
  sound.preload = "auto";
  const draw = () => {
    glyph.replaceChildren(icon(sound.paused ? "play" : "pause"));
    label.textContent = sound.paused ? pick("संदेश सुनें", "Hear the message") : pick("रोकें", "Pause");
  };
  sound.addEventListener("play", draw);
  sound.addEventListener("pause", draw);
  sound.addEventListener("timeupdate", () => bar.style.setProperty("--played", sound.currentTime / sound.duration || 0));
  button.addEventListener("click", () => (sound.paused ? press(button, () => sound.play()) : sound.pause()));
  return h("div", {}, button);
}
function answers(alert) {
  const send = (answer) => (e) => press(e.currentTarget, async () => {
    await call("POST", "/me/answer", { key, body: { run_id: alert.run_id, answer } });
    alert.status = answer;
    document.querySelector(".answers").replaceChildren(...answers(alert));
  });
  const help = h("button", { class: "btn btn--big btn--night", onclick: send("HELP") }, icon("phone"), pick("KVK से बात", "Talk to the KVK"));
  if (alert.status === "YES") {
    return [h("p", { class: "done" }, icon("check"), pick("जवाब दर्ज हो गया। आज शाम सिंचाई करें।", "Answer saved. Irrigate this evening.")), help];
  }
  if (alert.status === "HELP") return helpPanel();
  return [h("button", { class: "btn btn--primary btn--big", onclick: send("YES") }, icon("check"), pick("सिंचाई करूँगा", "I will irrigate")), help];
}
function helpPanel() {
  const input = h("input", { id: "phone", type: "tel", inputmode: "numeric", autocomplete: "tel-national", required: true, maxlength: 14 });
  const button = h("button", { class: "btn btn--primary btn--big" }, pick("मुझे फ़ोन करें", "Call me back"));
  const form = h("form", { class: "callback", novalidate: true, onsubmit: (event) => {
    event.preventDefault();
    press(button, async () => {
      try { await call("POST", "/me/callback", { key, body: { phone: input.value } }); } catch (error) {
        if (error.status === 400) error.friendly = pick("10 अंकों का मोबाइल नंबर लिखें।", "Enter a 10-digit mobile number.");
        throw error;
      }
      form.replaceWith(h("p", { class: "done" }, icon("check"), pick("नंबर KVK के लिए दर्ज हो गया।", "Your number is saved for the KVK.")));
    });
  } }, h("label", { for: "phone" }, pick("या अपना मोबाइल नंबर दें", "Or leave your mobile number")), input, button);
  return [h("a", { class: "btn btn--big btn--night", href: `tel:${KISAN_CALL_CENTRE.replaceAll("-", "")}` }, icon("phone"),
    h("span", {}, pick("किसान कॉल सेंटर", "Kisan Call Centre"), " ", h("span", { class: "unbroken" }, KISAN_CALL_CENTRE))), form];
}

/* Start */
addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  installPrompt = event;
  if (screen.querySelector(".practice")) home();
});
async function start() {
  show("page", header(), h("div", { class: "skeleton", role: "status", "aria-label": pick("खुल रहा है", "Loading") }));
  try {
    [config, key] = await Promise.all([call("GET", "/config"), palaKey.get()]);
    if (!key) return chooseVillage();
    await refresh();
    if (location.hash === "#alert") openAlert(); else home();
  } catch (error) {
    console.error(error);
    if (error.status === 401) return signedOut();
    show("page", header(), h("h1", {}, pick("नेटवर्क नहीं मिला", "No connection")),
      h("p", { class: "lead" }, pick("सिग्नल देखकर फिर कोशिश करें।", "Check your signal and try again.")),
      h("button", { class: "btn btn--primary btn--big", onclick: start }, pick("फिर कोशिश करें", "Try again")));
  }
}
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(console.error);
  navigator.serviceWorker.addEventListener("message", async (event) => {
    if (event.data !== "open-alert" || !key) return;
    await refresh().catch(console.error);
    openAlert();
  });
}
start();
