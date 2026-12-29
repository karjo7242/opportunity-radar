// Network first, cache as offline fallback
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const key = e.request.url.split('?')[0];
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); caches.open('radar-v1').then(c => c.put(key, copy)); }
    return r;
  }).catch(() => caches.match(key)));
});
