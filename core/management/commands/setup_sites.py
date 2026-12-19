"""Create locales, the two sites, sample page trees and their English translations.

Idempotent: every object is looked up first (by slug / translation key / hostname)
and only created when missing, so the command can be re-run safely.
"""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from wagtail.models import Locale, Page, Site
from wagtail_localize.operations import TranslationCreator

from core.models import Genre, ThemeSettings
from core.writing_templates import ensure_starter_templates
from news.models import CategoryPage, NewsHomePage, PostPage
from novels.models import BlogHomePage, NovelGenre, NovelIndexPage, NovelPage, ReviewPage

THEME_COLOURS = {"site_a": ("#b8893c", "#172a58"), "site_b": ("#3658d8", "#1f2b37")}

GENRES = [
    ("tien-hiep", "Tiên hiệp", "Xianxia"),
    ("ngon-tinh", "Ngôn tình", "Romance"),
    ("trinh-tham", "Trinh thám", "Mystery"),
]
CATEGORIES = [
    ("thoi-su", "Thời sự", "News"),
    ("kinh-te", "Kinh tế", "Business"),
    ("the-thao", "Thể thao", "Sports"),
]


def paragraph(text):
    return [("paragraph", f"<p>{text}</p>")]


class Command(BaseCommand):
    help = "Create (or update) Site A / Site B, sample pages, genres and English translations."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=443)
        parser.add_argument("--no-translations", action="store_true")

    def handle(self, *args, **options):
        with transaction.atomic():
            self._handle(*args, **options)
        # Run after COMMIT: Wagtail / wagtail-localize post-commit work (deferred tasks)
        # can re-save translated parents with a stale numchild.
        self.fix_numchild()
        self.stdout.write(self.style.SUCCESS("setup_sites: done"))

    def _handle(self, *args, **options):
        self.port = options["port"]
        vi, _ = Locale.objects.get_or_create(language_code="vi")
        en, _ = Locale.objects.get_or_create(language_code="en")
        self.vi, self.en = vi, en

        root = Page.get_first_root_node()
        self._remove_wagtail_welcome_page(root)

        genres = self.ensure_genres()
        home_a = self.ensure_site_a(root, genres)
        home_b = self.ensure_site_b(root)
        if created := ensure_starter_templates():
            self.stdout.write(f"setup_sites: {created} writing template(s) created")

        self.ensure_site(settings.SITE_A_HOSTNAME, home_a, "Novel Reviews", "site_a", default=True)
        self.ensure_site(settings.SITE_B_HOSTNAME, home_b, "Daily News", "site_b", default=False)

        if not options["no_translations"]:
            self.translate_tree(home_a)
            self.translate_tree(home_b)
            self.translate_genres(genres)

    # -- helpers -----------------------------------------------------------------
    def _remove_wagtail_welcome_page(self, root):
        for page in root.get_children():
            if page.specific_class is Page and page.slug == "home" and not page.get_children().exists():
                if not Site.objects.filter(root_page=page).exclude(hostname="localhost").exists():
                    Site.objects.filter(root_page=page).delete()
                    page.delete()
                    self.stdout.write("Removed default Wagtail welcome page")

    def child(self, parent, model, slug, **fields):
        existing = model.objects.child_of(parent).filter(slug=slug).first()
        if existing:
            return existing
        page = model(slug=slug, locale=parent.locale if parent.depth > 1 else self.vi, **fields)
        parent.add_child(instance=page)
        page.save_revision().publish()
        self.stdout.write(f"  + {model.__name__} /{slug}/")
        return page

    def ensure_genres(self):
        genres = []
        for slug, name_vi, _name_en in GENRES:
            genre, _ = Genre.objects.get_or_create(locale=self.vi, slug=slug, defaults={"name": name_vi})
            genres.append(genre)
        return genres

    def ensure_site_a(self, root, genres):
        home = self.child(root, BlogHomePage, "site-a-home", title="Review truyện",
                          intro="<p>Blog review truyện theo từng kỳ.</p>")
        index = self.child(home, NovelIndexPage, "truyen", title="Danh sách truyện", show_in_menus=True)
        novel = self.child(
            index, NovelPage, "truyen-mau", title="Truyện mẫu", original_title="Sample Novel",
            novel_author="Tác giả A", status=NovelPage.STATUS_ONGOING, total_chapters=200, overall_score=8,
            summary="<p>Tóm tắt không spoiler.</p>",
        )
        if not novel.novel_genres.exists():
            novel.novel_genres.add(NovelGenre(genre=genres[0]))
            novel.save_revision().publish()
        for n, (start, end) in enumerate([(1, 20), (21, 45)], start=1):
            self.child(
                novel, ReviewPage, f"ky-{n}", title=f"Mở đầu phần {n}", episode_number=n,
                chapter_from=start, chapter_to=end, score=7 + n % 2, has_spoiler=n == 2,
                date=timezone.localdate(), body=paragraph(f"Nội dung review kỳ {n}."),
            )
        return home

    def ensure_site_b(self, root):
        home = self.child(root, NewsHomePage, "site-b-home", title="Báo điện tử")
        for slug, title_vi, _title_en in CATEGORIES:
            category = self.child(home, CategoryPage, slug, title=title_vi, show_in_menus=True)
            self.child(
                category, PostPage, f"{slug}-bai-mau", title=f"Bài mẫu {title_vi}",
                is_featured=slug == "thoi-su", body=paragraph("Nội dung bài viết mẫu."),
            )
        return home

    def ensure_site(self, hostname, root_page, name, template_set, default):
        site = Site.objects.filter(hostname=hostname).first()
        if site is None:
            # Re-use Wagtail's initial "localhost" site for the default site.
            site = Site.objects.filter(hostname="localhost").first() if default else None
            site = site or Site(hostname=hostname)
        site.hostname = hostname
        site.port = self.port
        site.root_page = root_page
        site.site_name = name
        site.is_default_site = default
        site.save()
        theme = ThemeSettings.for_site(site)
        if not theme.template_set:
            theme.template_set = template_set
            # Accent colours of the two designs: Aurora gold (A) and AITECH24H action blue (B).
            theme.primary_color, theme.secondary_color = THEME_COLOURS.get(template_set, ("#1d4ed8", "#0f172a"))
            theme.save()
        self.stdout.write(f"Site {hostname}:{self.port} -> {root_page.title} ({template_set})")
        return site

    def translate_tree(self, home):
        """Translate the page tree into English with wagtail-localize (parents first)."""
        creator = TranslationCreator(user=None, target_locales=[self.en])
        for page in [home, *home.get_descendants()]:
            if page.get_translation_or_none(self.en) is None:
                creator.create_translations(page.specific)
                self.stdout.write(f"  ~ translated {page.url_path} -> en")

    def fix_numchild(self):
        """Recount treebeard's cached `numchild` for every page.

        Creating translated parents and children in one transaction can leave a
        translated parent with a stale numchild=0, which makes Wagtail's router treat
        it as a leaf (404 for all its children). Recounting is cheap and idempotent.
        """
        fixed = 0
        for page in Page.objects.all().only("id", "path", "depth", "numchild"):
            actual = Page.objects.filter(path__startswith=page.path, depth=page.depth + 1).count()
            if actual != page.numchild:
                Page.objects.filter(pk=page.pk).update(numchild=actual)
                fixed += 1
        if fixed:
            self.stdout.write(f"  fixed numchild on {fixed} page(s)")

    def translate_genres(self, genres):
        creator = TranslationCreator(user=None, target_locales=[self.en])
        en_names = {slug: name_en for slug, _vi, name_en in GENRES}
        for genre in genres:
            translation = genre.get_translation_or_none(self.en)
            if translation is None:
                creator.create_translations(genre)
                translation = genre.get_translation_or_none(self.en)
            if translation is not None and translation.name == genre.name:
                # Sample data: fill in the English name (normally done in the translation editor).
                translation.name = en_names[genre.slug]
                translation.save()
