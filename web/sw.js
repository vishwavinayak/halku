importScripts("/config.js", "/key.js");

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// The push is empty on purpose. The alert itself is fetched privately, with the farmer's own key.
async function showAlert() {
  let alert = null;
  try {
    const key = await self.palaKey.get();
    const response = await fetch(`${self.PALA_API}/me`, { headers: { authorization: `Bearer ${key}` } });
    if (response.ok) alert = (await response.json()).alert;
  } catch { /* Weak signal: still warn, with the general message below. */ }

  const english = alert?.lang === "en", say = (hi, en) => (english ? en : hi);
  let title = "पाला अलर्ट", body = "नई चेतावनी देखने के लिए दबाएँ।";
  if (alert) {
    const place = say(alert.village.name_hi, alert.village.name);
    const low = `${Math.round(alert.risk.low_c) || 0}°C`.replace("-", "−");
    title = say(`${place}: आज रात पाला पड़ सकता है`, `${place}: frost possible tonight`);
    if (alert.practice) title = say(`अभ्यास: ${place} में पाला`, `Practice: frost in ${place}`);
    else if (alert.reminder) title = say(`${place}: आपका जवाब बाकी है`, `${place}: please answer your frost alert`);
    body = say(`हवा ${low} तक गिर सकती है। संदेश सुनने के लिए दबाएँ।`, `Air may fall to ${low}. Tap to hear the message.`);
  }
  await self.registration.showNotification(title, {
    body, lang: say("hi", "en"), icon: "/icon-192.png", tag: "pala-alert", renotify: true, requireInteraction: true,
    vibrate: [400, 150, 400, 150, 800],
  });
}
self.addEventListener("push", (event) => event.waitUntil(showAlert()));

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil((async () => {
    const open = (await self.clients.matchAll({ type: "window" })).find((tab) => new URL(tab.url).pathname === "/app.html");
    if (!open) return self.clients.openWindow("/app.html#alert");
    open.postMessage("open-alert");
    return open.focus();
  })());
});
