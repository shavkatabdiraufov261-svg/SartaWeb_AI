"""PWA: manifest va service worker. Service worker saytning ildizidan (/sw.js) berilishi kerak,
shunda u butun sayt (scope '/') ustidan ishlaydi."""
import json

from django.http import HttpResponse, JsonResponse
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import cache_control

CACHE_VERSION = 'sartaweb-v9'

SW_JS = """
const CACHE = '%(cache)s';
const OFFLINE_URL = '/offline/';
const PRECACHE = [OFFLINE_URL, '%(css)s', '%(logo)s'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // Statik fayllar: avval internetdan (yangi dizayn darhol chiqadi), internet yo'q bo'lsa keshdan
  if (url.pathname.startsWith('/static/')) {
    event.respondWith(
      fetch(req).then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
        return res;
      }).catch(() => caches.match(req))
    );
    return;
  }

  // Sahifalar: har doim internetdan (login/ma'lumotlar eskirmasligi uchun), internet yo'q bo'lsa offline sahifa
  if (req.mode === 'navigate') {
    event.respondWith(fetch(req).catch(() => caches.match(OFFLINE_URL)));
  }
});
"""

OFFLINE_HTML = """<!DOCTYPE html>
<html lang="uz"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Internet yo‘q — SartaWeb</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
background:#0d0d0d;color:#fff;font-family:system-ui,sans-serif;text-align:center;padding:24px}
h1{font-size:1.5rem;margin:0 0 8px}p{color:#aaa;margin:0 0 20px}
button{background:#f5c518;color:#111;border:0;border-radius:12px;padding:12px 22px;font-size:1rem;font-weight:600}
</style></head><body><div>
<h1>Internet aloqasi yo‘q</h1><p>Aloqa tiklangach, qayta urinib ko‘ring.</p>
<button onclick="location.reload()">Qayta yuklash</button>
</div></body></html>"""


def install_page(request):
    """Ilovani telefonga o'rnatish bo'yicha ochiq sahifa (/ilova/)."""
    from django.shortcuts import render
    return render(request, 'orders/install.html')


@cache_control(max_age=3600)
def manifest(request):
    data = {
        'name': 'SartaWeb',
        'short_name': 'SartaWeb',
        'description': 'Sartaroshxona zakazlari va qarzlarini boshqarish',
        'lang': 'uz',
        'start_url': reverse('home') + '?source=pwa',
        'scope': '/',
        'display': 'standalone',
        'orientation': 'portrait',
        'background_color': '#0d0d0d',
        'theme_color': '#0d0d0d',
        'icons': [
            {'src': static('orders/pwa/icon-192.png'), 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
            {'src': static('orders/pwa/icon-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
            {'src': static('orders/pwa/icon-maskable-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
    }
    return JsonResponse(data, content_type='application/manifest+json', json_dumps_params={'ensure_ascii': False})


@cache_control(no_cache=True, max_age=0)
def service_worker(request):
    js = SW_JS % {
        'cache': CACHE_VERSION,
        'css': static('orders/styles.css'),
        'logo': static('orders/brend.png'),
    }
    response = HttpResponse(js, content_type='application/javascript')
    response['Service-Worker-Allowed'] = '/'
    return response


@cache_control(max_age=3600)
def offline(request):
    return HttpResponse(OFFLINE_HTML)
