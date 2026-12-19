"""
Shared settings. Environment-specific values come from .env via django-environ.
dev.py / production.py / test.py import from here.
"""

import json
from pathlib import Path

import environ
from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
SECRET_KEY = env("SECRET_KEY", default="")
DEBUG = env.bool("DEBUG", default=False)

ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS",
    default=["domaina.com", "www.domaina.com", "domainb.com", "www.domainb.com"],
)
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[
        "https://domaina.com",
        "https://www.domaina.com",
        "https://domainb.com",
        "https://www.domainb.com",
    ],
)

SITE_A_HOSTNAME = env("SITE_A_HOSTNAME", default="domaina.com").lower()
SITE_B_HOSTNAME = env("SITE_B_HOSTNAME", default="domainb.com").lower()

# Admin is mounted at ADMIN_URL and only answered on ADMIN_HOST (see core.middleware).
ADMIN_HOST = env("ADMIN_HOST", default=SITE_A_HOSTNAME).lower()
ADMIN_URL = env("ADMIN_URL", default="quan-tri-he-thong/").strip("/") + "/"

INSTALLED_APPS = [
    "core",
    "novels",
    "news",
    # Content import: must come before wagtail.admin, whose page create/edit templates it extends.
    "wagtail_content_import",
    "wagtail_content_import.pickers.google",
    # wagtail-localize: "wagtail_localize.locales" REPLACES "wagtail.locales"
    "wagtail_localize",
    "wagtail_localize.locales",
    "wagtail.contrib.settings",
    "wagtail.contrib.routable_page",
    "wagtail.contrib.sitemaps",
    "wagtail.contrib.frontend_cache",
    "wagtail.contrib.redirects",
    "wagtail.contrib.table_block",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    "axes",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "django.contrib.postgres",  # Wagtail database search backend on PostgreSQL
]

MIDDLEWARE = [
    # Answers /healthz/ before host validation / SSL redirect (internal Docker healthcheck).
    "core.middleware.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise must come right after SecurityMiddleware.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.WwwRedirectMiddleware",
    "core.middleware.AdminHostMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # LocaleMiddleware: after SessionMiddleware, before CommonMiddleware.
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.CacheControlMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
    # AxesMiddleware should be last.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "wagtail.contrib.settings.context_processors.settings",
                "core.context_processors.site_context",
            ],
        },
    },
]

# ---------------------------------------------------------------------------
# Database & cache
# ---------------------------------------------------------------------------
DATABASES = {
    "default": env.db(
        "DATABASE_URL", default="postgres://wagtail:wagtail@localhost:5432/wagtail"
    )
}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "wt",
        "TIMEOUT": 600,
    },
    # Wagtail looks up rendition URLs here before hitting the DB.
    "renditions": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "rend",
        "TIMEOUT": 60 * 60 * 24 * 7,
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Auth & django-axes
# ---------------------------------------------------------------------------
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # must be first
    "django.contrib.auth.backends.ModelBackend",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
AXES_FAILURE_LIMIT = env.int("AXES_FAILURE_LIMIT", default=5)
AXES_COOLOFF_TIME = env.float("AXES_COOLOFF_HOURS", default=1.0)  # hours
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]  # lock the (user, IP) pair
AXES_RESET_ON_SUCCESS = True
# Cloudflare -> Traefik -> Django: trust CF-Connecting-IP ONLY because the origin
# accepts traffic exclusively from Cloudflare (Tunnel or DOCKER-USER firewall).
# If the origin is reachable directly, anyone can forge this header.
AXES_IPWARE_META_PRECEDENCE_ORDER = ("HTTP_CF_CONNECTING_IP", "REMOTE_ADDR")

# ---------------------------------------------------------------------------
# i18n
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "vi"
LANGUAGES = [
    ("vi", _("Tiếng Việt")),
    ("en", _("English")),
]
WAGTAIL_I18N_ENABLED = True
WAGTAIL_CONTENT_LANGUAGES = LANGUAGES
# ASCII slugs ("gia-vang", not "giá-vàng"): the admin transliterates as you type and
# core.slugs.AsciiSlugMixin enforces it on save.
WAGTAIL_ALLOW_UNICODE_SLUGS = False
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

# Machine translation: optional, enabled only when an API key is present.
if env("DEEPL_API_KEY", default=""):
    WAGTAILLOCALIZE_MACHINE_TRANSLATOR = {
        "CLASS": "wagtail_localize.machine_translators.deepl.DeepLTranslator",
        "OPTIONS": {"AUTH_KEY": env("DEEPL_API_KEY")},
    }
elif env("GOOGLE_TRANSLATE_PROJECT_ID", default=""):
    WAGTAILLOCALIZE_MACHINE_TRANSLATOR = {
        "CLASS": "wagtail_localize.machine_translators.google.GoogleCloudTranslator",
        "OPTIONS": {
            "CREDENTIALS_PATH": env("GOOGLE_APPLICATION_CREDENTIALS", default=""),
            "PROJECT_ID": env("GOOGLE_TRANSLATE_PROJECT_ID"),
        },
    }

# Content import (wagtail-content-import). Word (.docx) and Markdown (.md) uploads always
# work; "Import from Google Docs" appears only when the Google Picker is configured.
# The picker runs in the editor's browser, so it needs the OAuth client ID and project ID
# (both public) but never the client secret.
if env("GOOGLE_DOCS_CLIENT_ID", default="") and env("GOOGLE_DOCS_PICKER_API_KEY", default=""):
    WAGTAILCONTENTIMPORT_GOOGLE_OAUTH_CLIENT_CONFIG = json.dumps({"web": {
        "client_id": env("GOOGLE_DOCS_CLIENT_ID"),
        "project_id": env("GOOGLE_DOCS_PROJECT_ID", default=""),
    }})
    WAGTAILCONTENTIMPORT_GOOGLE_PICKER_API_KEY = env("GOOGLE_DOCS_PICKER_API_KEY")

# ---------------------------------------------------------------------------
# Static & media
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

USE_R2 = env.bool("USE_R2", default=False)
if USE_R2:
    _r2_endpoint = f"https://{env('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com"
    _r2_common = {
        "endpoint_url": _r2_endpoint,
        "region_name": "auto",
        "access_key": env("R2_ACCESS_KEY_ID"),
        "secret_key": env("R2_SECRET_ACCESS_KEY"),
        "signature_version": "s3v4",
    }
    _default_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            **_r2_common,
            "bucket_name": env("R2_BUCKET_NAME"),
            "custom_domain": env("R2_CUSTOM_DOMAIN"),  # never *.r2.dev
            "querystring_auth": False,
            "file_overwrite": False,
            "object_parameters": {"CacheControl": "public, max-age=31536000, immutable"},
        },
    }
else:
    _default_storage = {"BACKEND": "django.core.files.storage.FileSystemStorage"}

STORAGES = {
    "default": _default_storage,
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Documents are always streamed through Django ("serve_view") so that Wagtail's
# collection privacy / login checks run on every download. The "redirect" method
# would hand out the direct object URL on the (public) media domain and bypass them.
# For truly confidential files, point a custom document model's FileField at a
# separate *private* R2 bucket (see docs/cloudflare.md).
WAGTAILDOCS_SERVE_METHOD = "serve_view"

# Upload limits — keep in sync with the Traefik "buffering" middleware.
MAX_UPLOAD_MB = env.int("MAX_UPLOAD_MB", default=20)
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
WAGTAILIMAGES_MAX_UPLOAD_SIZE = MAX_UPLOAD_MB * 1024 * 1024
WAGTAILIMAGES_FORMAT_CONVERSIONS = {"bmp": "webp", "gif": "gif"}

# ---------------------------------------------------------------------------
# Wagtail
# ---------------------------------------------------------------------------
WAGTAIL_SITE_NAME = "Wagtail Multisite"
WAGTAILADMIN_BASE_URL = f"https://{ADMIN_HOST}"
WAGTAILSEARCH_BACKENDS = {
    "default": {"BACKEND": "wagtail.search.backends.database"},
}
WAGTAILEMBEDS_RESPONSIVE_HTML = True

# Cloudflare cache purge — one backend per zone, limited with HOSTNAMES.
WAGTAILFRONTENDCACHE = {}
if env("CLOUDFLARE_PURGE_TOKEN", default=""):
    WAGTAILFRONTENDCACHE = {
        "cloudflare_a": {
            "BACKEND": "wagtail.contrib.frontend_cache.backends.CloudflareBackend",
            "BEARER_TOKEN": env("CLOUDFLARE_PURGE_TOKEN"),
            "ZONEID": env("CLOUDFLARE_ZONE_ID_A"),
            "HOSTNAMES": [SITE_A_HOSTNAME],
        },
        "cloudflare_b": {
            "BACKEND": "wagtail.contrib.frontend_cache.backends.CloudflareBackend",
            "BEARER_TOKEN": env("CLOUDFLARE_PURGE_TOKEN"),
            "ZONEID": env("CLOUDFLARE_ZONE_ID_B"),
            "HOSTNAMES": [SITE_B_HOSTNAME],
        },
    }
WAGTAILFRONTENDCACHE_LANGUAGES = ["vi", "en"]

# Cache-Control values emitted by core.middleware.CacheControlMiddleware
PUBLIC_CACHE_CONTROL = "public, max-age=0, s-maxage=300"
PRIVATE_CACHE_CONTROL = "private, no-store"

# ---------------------------------------------------------------------------
# Email — Django 6.1 MAILERS
# ---------------------------------------------------------------------------
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default=f"no-reply@{SITE_A_HOSTNAME}")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": env("EMAIL_HOST", default="localhost"),
            "port": env.int("EMAIL_PORT", default=587),
            "username": env("EMAIL_HOST_USER", default=""),
            "password": env("EMAIL_HOST_PASSWORD", default=""),
            "use_tls": env.bool("EMAIL_USE_TLS", default=True),
            "timeout": 10,
        },
    }
}

# ---------------------------------------------------------------------------
# Logging to stdout
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO"), "propagate": False},
        "axes": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django_tasks": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# Tailwind: production uses the CSS built by the standalone CLI; dev may use the CDN.
TAILWIND_USE_CDN = False
