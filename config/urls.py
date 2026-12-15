from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.urls import include, path
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

from core import views as core_views

# Outside i18n_patterns: admin, documents, sitemap, robots, healthz.
# NOTE: Django's own admin is intentionally NOT mounted, so /admin/ is 404 everywhere.
urlpatterns = [
    path(settings.ADMIN_URL, include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("sitemap.xml", core_views.sitemap, name="sitemap"),
    path("robots.txt", core_views.robots_txt, name="robots_txt"),
    path("healthz/", core_views.healthz, name="healthz"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Public site: "/" = Vietnamese (default, no prefix), "/en/" = English.
urlpatterns += i18n_patterns(
    path("search/", core_views.search, name="search"),
    path("", include(wagtail_urls)),
    prefix_default_language=False,
)
