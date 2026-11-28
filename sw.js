const CACHE = "schmid-karte-30";
const FILES = [
  "./index.html",
  "./karte.json",
  "./manifest.webmanifest",
  "./editor.html",
  "./theke.html",
  "./kasse.html",
  "./qr.html",
  "./gespraech.html",
  "./stil.html",
  "./orders-api.js",
  "./sw.js",
  "./fonts/wix-display.woff2",
  "./fonts/wix-text-400.woff2",
  "./fonts/wix-text-500.woff2",
  "./fonts/wix-text-600.woff2",
  "./bilder/logo-black.png",
  "./bilder/logo-aehre.png",
  "./bilder/schmid-fruehstueck.jpg",
  "./bilder/holm-croissant.jpg",
  "./bilder/holm-lauge.jpg",
  "./bilder/holm-pflaume.jpg",
  "./bilder/bayerisch.jpg",
  "./bilder/muesli.jpg",
  "./bilder/prinzregent.jpg",
  "./bilder/espresso.jpg",
  "./bilder/minze.jpg",
  "./bilder/orangensaft.jpg",
  "./bilder/weissbier.jpg",
  "./bilder/weisswein.jpg",
  "./bilder/kaffee.jpg",
  "./bilder/cappuccino.jpg",
  "./bilder/latte.jpg",
  "./bilder/milchkaffee.jpg",
  "./bilder/macchiato.jpg",
  "./bilder/espresso-doppelt.jpg",
  "./bilder/schoko.jpg",
  "./bilder/milch-honig.jpg",
  "./bilder/tee.jpg",
  "./bilder/morgen.jpg",
  "./bilder/spezial.jpg",
  "./bilder/maucher.jpg",
  "./bilder/vital.jpg",
  "./bilder/zwei.jpg",
  "./bilder/storchen.jpg",
  "./bilder/obst.jpg",
  "./bilder/kuchen.jpg",
  "./bilder/sahne.jpg",
  "./bilder/butterkrem.jpg",
  "./bilder/sacher.jpg",
  "./bilder/roulade.jpg",
  "./bilder/plunder.jpg",
  "./bilder/cola.jpg",
  "./bilder/fanta.jpg",
  "./bilder/spezi.jpg",
  "./bilder/aperol.jpg",
  "./bilder/aperol-spritz.jpg",
  "./bilder/hugo.jpg",
  "./bilder/prosecco-glas.jpg",
  "./bilder/baileys.jpg",
  "./bilder/ramazzotti.jpg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(FILES)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))
        .then(() => self.clients.claim())
    )
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.pathname.includes("/api/")) return;
  if (url.pathname.endsWith("/karte.json") || url.pathname.endsWith("karte.json")) {
    event.respondWith(
      fetch(event.request).then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      }).catch(() => caches.match("./karte.json"))
    );
    return;
  }
  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      }).catch(() => {
        if (event.request.mode === "navigate") return caches.match("./index.html");
      });
    })
  );
});
