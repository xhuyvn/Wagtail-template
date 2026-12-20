from django.conf import settings
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET
from wagtail.contrib.sitemaps.views import sitemap as wagtail_sitemap
from wagtail.models import Locale, Page, Site

MAX_QUERY_LENGTH = 200  # longer queries are cut: bounds database search work


@require_GET
def healthz(request):
    # Normally answered by HealthCheckMiddleware; kept as a regular URL as well.
    return HttpResponse("ok", content_type="text/plain")


@require_GET
def sitemap(request):
    """Per-site sitemap (the site is resolved from the Host header), with hreflang alternates."""
    return wagtail_sitemap(request)


@require_GET
@cache_control(public=True, max_age=0, s_maxage=3600)
def robots_txt(request):
    site = Site.find_for_request(request)
    host = site.hostname if site else request.get_host()
    # The admin path is left out on purpose: listing it would publish the hidden URL, and
    # Wagtail's admin pages already send <meta name="robots" content="noindex">.
    lines = [
        "User-agent: *",
        "Disallow: /search/",
        "Disallow: /en/search/",
        "",
        f"Sitemap: https://{host}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


def search(request):
    """Database-backed search, limited to the current site and the active language."""
    from core.models import get_template_set

    query = (request.GET.get("q") or "").strip()[:MAX_QUERY_LENGTH]
    site = Site.find_for_request(request)
    results = Page.objects.none()
    if query and site is not None:
        locale = Locale.get_active()
        root = site.root_page.get_translation_or_none(locale) or site.root_page
        results = (
            Page.objects.live().public().descendant_of(root).filter(locale=locale)
            .specific().search(query, operator="and")
        )
    paginator = Paginator(results, 10)
    try:
        page_obj = paginator.page(request.GET.get("page", 1))
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    template_set = get_template_set(request)
    return render(
        request,
        [f"{template_set}/search.html", "default/search.html"],
        {"query": query, "results": page_obj, "is_search": True},
    )
