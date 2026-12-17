"""Turn existing non-ASCII page slugs into ASCII ones ("giá-vàng" -> "gia-vang").

Dry run by default; pass --apply to save. Wagtail's redirects app records a
redirect from the old URL when a live page's slug changes, so old links keep working.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from wagtail.models import Page

from core.slugs import vi_slugify


def _unique_slug(page, base):
    siblings = Page.objects.sibling_of(page, inclusive=False).values_list("slug", flat=True)
    taken = set(siblings)
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


class Command(BaseCommand):
    help = "Convert non-ASCII page slugs to ASCII (dry run unless --apply)."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Save the changes.")

    def handle(self, *args, apply=False, **options):
        pages = [p for p in Page.objects.filter(depth__gt=1).order_by("path") if not p.slug.isascii()]
        if not pages:
            self.stdout.write("All page slugs are already ASCII.")
            return

        with transaction.atomic():
            for page in pages:
                page = page.specific
                new_slug = _unique_slug(page, vi_slugify(page.slug) or vi_slugify(page.title) or f"page-{page.pk}")
                self.stdout.write(f"{page.pk}: {page.url_path}  ->  {new_slug}")
                if not apply:
                    continue
                page.slug = new_slug
                page.save()
                # The next publish of the latest revision must not bring the old slug back.
                revision = page.latest_revision
                if revision is not None and revision.content.get("slug") != new_slug:
                    revision.content["slug"] = new_slug
                    revision.save(update_fields=["content"])

        verb = "Updated" if apply else "Would update"
        self.stdout.write(self.style.SUCCESS(f"{verb} {len(pages)} page(s)."))
        if not apply:
            self.stdout.write("Run again with --apply to save.")
