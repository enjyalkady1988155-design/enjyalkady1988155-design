// Offline cache — static files only, no network data.
var CACHE = "shh-v2";
var FILES = ["index.html", "styles.css", "data.js", "logic.js", "app.js", "manifest.webmanifest", "icon.svg"];
self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(FILES); }));
});
self.addEventListener("fetch", function (e) {
  e.respondWith(caches.match(e.request).then(function (r) { return r || fetch(e.request); }));
});
