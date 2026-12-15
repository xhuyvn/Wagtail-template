"""Purge Cloudflare for the *parents* of a page that was published / unpublished.

wagtail.contrib.frontend_cache already purges the page itself. A new review or
post also changes the listing pages above it (home, category, novel, novel index)
and the RSS feeds, so those are purged here too.
"""

import logging

from django.conf import settings
from django.dispatch import receiver
from wagtail.signals import page_published, page_unpublished

logger = logging.getLogger(__name__)

LISTING_MODELS = {
    "novels.bloghomepage",
    "novels.novelindexpage",
    "novels.novelpage",
    "news.newshomepage",
    "news.categorypage",
}
FEED_MODELS = {"novels.bloghomepage", "novels.novelpage"}


def listing_ancestors(page):
    for ancestor in page.get_ancestors().specific(defer=True):
        if ancestor._meta.label_lower in LISTING_MODELS:
            yield ancestor


@receiver(page_published)
@receiver(page_unpublished)
def purge_listing_pages(sender, instance, **kwargs):
    if not getattr(settings, "WAGTAILFRONTENDCACHE", None):
        return
    from wagtail.contrib.frontend_cache.utils import PurgeBatch

    batch = PurgeBatch()
    for ancestor in listing_ancestors(instance):
        batch.add_page(ancestor)
        if ancestor._meta.label_lower in FEED_MODELS:
            url = ancestor.get_full_url()
            if url:
                batch.add_urls([url + "feed/", url + "feed/atom/"])
    if instance._meta.label_lower in FEED_MODELS:
        url = instance.get_full_url()
        if url:
            batch.add_urls([url + "feed/", url + "feed/atom/"])
    try:
        batch.purge()
    except Exception:  # never block publishing because the CDN API failed
        logger.exception("Cloudflare purge failed for page %s", instance.pk)
