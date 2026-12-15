import json

from django import template
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.urls import translate_url
from django.utils.html import _json_script_escapes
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
