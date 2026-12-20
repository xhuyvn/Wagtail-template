from django.conf import settings
from django.db import connection
from django.http import Http404, HttpResponse, HttpResponsePermanentRedirect
from django.utils.cache import patch_cache_control

HEALTHZ_PATH = "/healthz/"


class HealthCheckMiddleware:
    """Answer /healthz/ before host validation and the HTTPS redirect.

    The Docker HEALTHCHECK calls http://127.0.0.1:8000/healthz/ — a Host that is
    (deliberately) not in ALLOWED_HOSTS and a plain-HTTP request. Handling it first
    keeps ALLOWED_HOSTS strict and avoids a 301 (SECURE_REDIRECT_EXEMPT also covers it).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == HEALTHZ_PATH:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
            except Exception:  # noqa: BLE001
                response = HttpResponse("db unavailable", status=503, content_type="text/plain")
            else:
                response = HttpResponse("ok", content_type="text/plain")
            response["Cache-Control"] = settings.PRIVATE_CACHE_CONTROL
            return response
        return self.get_response(request)


class WwwRedirectMiddleware:
    """301 www.<domain> -> <domain> (belt-and-braces; Traefik does this first)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().lower()
        if host.startswith("www."):
            return HttpResponsePermanentRedirect(
                f"{request.scheme}://{host[4:]}{request.get_full_path()}"
            )
        return self.get_response(request)


class AdminHostMiddleware:
    """Expose the Wagtail admin (ADMIN_URL) only on ADMIN_HOST; 404 elsewhere."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.admin_prefix = "/" + settings.ADMIN_URL.strip("/") + "/"

    def __call__(self, request):
        if request.path.startswith(self.admin_prefix) or request.path == self.admin_prefix.rstrip("/"):
            host = request.get_host().split(":")[0].lower()
            if host != settings.ADMIN_HOST:
                raise Http404()
            request.is_admin_request = True
        return self.get_response(request)


class CacheControlMiddleware:
    """Cache-Control for Cloudflare.

    * Public, anonymous GET pages: ``public, max-age=0, s-maxage=300`` (edge caches 5 min,
      browsers always revalidate).
    * Logged-in users, previews, admin, search, non-GET and error responses:
      ``private, no-store`` so the Wagtail userbar can never be cached at the edge.
    """

    PRIVATE_PREFIXES = ("/search/", "/en/search/", "/documents/")

    def __init__(self, get_response):
        self.get_response = get_response
        self.admin_prefix = "/" + settings.ADMIN_URL.strip("/") + "/"

    def is_private(self, request, response):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            return True
        if request.method not in ("GET", "HEAD"):
            return True
        if getattr(request, "is_preview", False):
            return True
        if getattr(request, "is_restricted_page", False):  # password / login / group-only page
            return True
        if request.path.startswith(self.admin_prefix):
            return True
        if request.path.startswith(self.PRIVATE_PREFIXES):
            return True
        if response.status_code not in (200, 301, 404):
            return True
        return False

    def __call__(self, request):
        response = self.get_response(request)
        if self.is_private(request, response):
            if "Cache-Control" in response:
                del response["Cache-Control"]
            patch_cache_control(response, private=True, no_store=True)
        elif "Cache-Control" not in response:
            response["Cache-Control"] = settings.PUBLIC_CACHE_CONTROL
        return response
