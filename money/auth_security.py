"""Best-effort login throttling for a single-process classroom deployment.

Uses Django's configured cache. For multi-instance production replace the
local-memory backend with shared Redis and a proven intrusion-control service.
"""
import hashlib
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.http import HttpResponse
from django.utils.html import escape

WINDOW_SECONDS = 15 * 60
MAX_FAILURES = 5


def _key(username, client_ip):
    raw = (username.casefold().strip() + "|" + client_ip).encode("utf-8")
    return "seedcast:login:" + hashlib.sha256(raw).hexdigest()


class ThrottledLoginView(LoginView):
    template_name = "registration/login.html"

    def _cache_key(self):
        # Remote address comes from trusted Django/web-server metadata; do not
        # trust client-supplied X-Forwarded-For headers.
        return _key(self.request.POST.get("username", ""), self.request.META.get("REMOTE_ADDR", ""))

    def post(self, request, *args, **kwargs):
        key = self._cache_key()
        if cache.get(key, 0) >= MAX_FAILURES:
            response = HttpResponse("Too many unsuccessful login attempts. Try again later.", status=429)
            response["Retry-After"] = str(WINDOW_SECONDS)
            return response
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            # Failed authentication: forms returned with errors.
            if cache.add(key, 1, WINDOW_SECONDS):
                pass
            else:
                try:
                    cache.incr(key)
                except ValueError:
                    cache.set(key, 1, WINDOW_SECONDS)
        elif response.status_code in (301, 302, 303):
            cache.delete(key)
        return response
