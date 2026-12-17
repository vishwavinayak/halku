// The farmer's key lives in Cache Storage because both the app and its service worker can read it there.
const CACHE = "pala-key", URL_ = "/__key";
self.palaKey = {
  async get() {
    const hit = await (await caches.open(CACHE)).match(URL_);
    return hit ? hit.text() : null;
  },
  async set(value) { await (await caches.open(CACHE)).put(URL_, new Response(value)); },
  async clear() { await caches.delete(CACHE); },
};
