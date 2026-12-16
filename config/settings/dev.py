from .base import *  # noqa: F401,F403
from .base import env

DEBUG = env.bool("DEBUG", default=True)
SECRET_KEY = env("SECRET_KEY", default="dev-only-insecure-key")
ALLOWED_HOSTS = ["*"]
TAILWIND_USE_CDN = env.bool("TAILWIND_USE_CDN", default=True)

# Local file system for media unless USE_R2=True in .env (handled in base).
if not env.bool("USE_REDIS", default=False):
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
        "renditions": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "renditions"},
    }

MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}
WAGTAILADMIN_BASE_URL = env("WAGTAILADMIN_BASE_URL", default="http://localhost:8000")
