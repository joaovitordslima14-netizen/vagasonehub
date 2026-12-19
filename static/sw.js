// Service worker mínimo: permite instalar como app e abre rápido.
// Não guarda páginas com dados pessoais em cache.
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).catch(() =>
    new Response('Sem conexão. Tenta de novo quando a internet voltar.',
                 {headers: {'Content-Type': 'text/plain; charset=utf-8'}})));
});
