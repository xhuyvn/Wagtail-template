import json

from django import template
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.urls import translate_url
from django.utils.html import _json_script_escapes, strip_tags
from django.utils.safestring import mark_safe
from django.utils.translation import get_language
from wagtail.models import Locale, Page, Site

register = template.Library()


def _locale(code):
    try:
        return Locale.objects.get(language_code=code)
    except Locale.DoesNotExist:
        return None


def _is_page(obj):
    return isinstance(obj, Page) and obj.pk is not None


@register.simple_tag(takes_context=True)
def language_links(context):
    """Links for the navbar language switcher.

    * Wagtail page: the *published* translation of the same page; if there is none,
      the home page of that language on the same site.
    * Any other view (search, ...): same path, only the language prefix changes.
    """
    request = context["request"]
    page = context.get("page")
    current = get_language()
    site = Site.find_for_request(request)
    links = []
    for code, name in settings.LANGUAGES:
        url = None
        if _is_page(page) and not context.get("is_search"):
            locale = _locale(code)
            if locale is not None:
                translation = page.get_translation_or_none(locale)
                if translation is not None and translation.live:
                    url = translation.get_url(request)
                if url is None and site is not None:
                    home = site.root_page.get_translation_or_none(locale)
                    if home is not None and home.live:
                        url = home.get_url(request)
        else:
            url = translate_url(request.get_full_path(), code)
        if not url:
            url = "/" if code == settings.LANGUAGE_CODE else f"/{code}/"
        links.append({"code": code, "name": name, "url": url, "active": code == current})
    return links


@register.inclusion_tag("partials/hreflang.html", takes_context=True)
def hreflang_tags(context):
    """<link rel=alternate hreflang> for published translations + x-default + canonical."""
    request = context["request"]
    page = context.get("page")
    alternates, x_default, canonical = [], None, None
    if _is_page(page):
        canonical = page.get_full_url(request)
        translations = page.get_translations(inclusive=True).live().public().select_related("locale")
        for tr in translations:
            url = tr.get_full_url(request)
            if not url:
                continue
            alternates.append({"lang": tr.locale.language_code, "url": url})
            if tr.locale.language_code == settings.LANGUAGE_CODE:
                x_default = url
    else:
        base = request.build_absolute_uri("/").rstrip("/")
        path = request.get_full_path()
        canonical = request.build_absolute_uri(path)
        for code, _name in settings.LANGUAGES:
            url = base + translate_url(path, code)
            alternates.append({"lang": code, "url": url})
            if code == settings.LANGUAGE_CODE:
                x_default = url
    alternates.sort(key=lambda a: a["lang"] != settings.LANGUAGE_CODE)
    return {"alternates": alternates, "x_default": x_default, "canonical": canonical}


@register.simple_tag(takes_context=True)
def json_ld(context, obj=None):
    request = context["request"]
    obj = obj or context.get("page")
    if not hasattr(obj, "get_json_ld"):
        return ""
    data = obj.get_json_ld(request)
    text = json.dumps(data, cls=DjangoJSONEncoder, ensure_ascii=False).translate(_json_script_escapes)
    return mark_safe(f'<script type="application/ld+json">{text}</script>')


@register.filter
def range_to(start, end):
    return range(start, end + 1)


WORDS_PER_MINUTE = 220


def _stream_text(data):
    """All text inside StreamField raw data (block values, nested structs and lists)."""
    if isinstance(data, str):
        yield data
    elif isinstance(data, dict):
        # A stream child is {"type", "value", "id"}; only its value holds content.
        if "type" in data and "value" in data:
            yield from _stream_text(data["value"])
        else:
            for value in data.values():
                yield from _stream_text(value)
    elif isinstance(data, (list, tuple)):
        for item in data:
            yield from _stream_text(item)


@register.filter
def reading_time(page):
    """Estimated minutes to read a page's `body` StreamField (at least 1).

    Reads the raw JSON, so nothing is rendered: cheap enough for listing cards.
    """
    body = getattr(page, "body", None)
    raw = getattr(body, "raw_data", None)
    if raw is None:
        return 1
    text = strip_tags(" ".join(_stream_text(list(raw))))
    words = len(text.split())
    return max(1, round(words / WORDS_PER_MINUTE))


@register.filter
def initials(name):
    """'Nguyễn Văn An' -> 'NA' (avatar placeholder, no photo needed)."""
    parts = str(name or "").split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()
