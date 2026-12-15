from .base import *  # noqa: F401,F403
from .base import env

SECRET_KEY = "test-secret-key"
DEBUG = False
DATABASES = {"default": env.db("TEST_DATABASE_URL", default="sqlite:///:memory:")}
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "renditions": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "renditions"},
}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
ALLOWED_HOSTS = ["domaina.com", "www.domaina.com", "domainb.com", "www.domainb.com", "testserver"]
ADMIN_HOST = "domaina.com"
ADMIN_URL = "quan-tri-he-thong/"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
WAGTAILFRONTENDCACHE = {}
AXES_FAILURE_LIMIT = 3
WAGTAILSEARCH_BACKENDS = {"default": {"BACKEND": "wagtail.search.backends.database"}}
