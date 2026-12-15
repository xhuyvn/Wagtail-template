from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import SECRET_KEY, env

DEBUG = False
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY must be set in the environment.")

# --- Reverse proxy (Cloudflare -> Traefik -> gunicorn) ---------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Traefik passes the original Host header through unchanged, so there is no
# need to trust X-Forwarded-Host (which a client could otherwise spoof).
USE_X_FORWARDED_HOST = False

# --- Security headers: set ONLY here (not in Traefik, not in Cloudflare) ----
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
# DENY is safe with Wagtail 8.1: the admin preview views are decorated with
# xframe_options_sameorigin_override, so live preview still renders inside the
# admin iframe while every public page refuses to be framed. If a custom view
# ever needs to be framed by the admin, decorate that view only rather than
# switching the global value to "SAMEORIGIN".
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
