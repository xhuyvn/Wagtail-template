"""Site A (Aurora) and site B (AITECH24H) designs ported from the cms_local React templates."""
import re

import pytest
from django.conf import settings
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import Site

from core.models import Author, ThemeSettings
from core.templatetags.core_tags import initials, reading_time
from news.models import CategoryPage, PostPage
from novels.models import NovelPage, ReviewPage

pytestmark = pytest.mark.django_db

SITE_A_PAGES = ["/", "/truyen/", "/truyen/truyen-mau/", "/truyen/truyen-mau/ky-1/", "/truyen/truyen-mau/ky-2/", "/search/?q=mẫu"]
SITE_B_PAGES = ["/", "/thoi-su/", "/thoi-su/thoi-su-bai-mau/", "/search/?q=mẫu"]


def words(n):
    return [("paragraph", "<p>" + " ".join(["chữ"] * n) + "</p>")]


# --- Every page renders with its own design, in both languages ---------------------------
@pytest.mark.parametrize("prefix", ["", "/en"])
@pytest.mark.parametrize("path", SITE_A_PAGES)
def test_site_a_pages_use_aurora(client_a, prefix, path):
    response = client_a.get(prefix + path)
    assert response.status_code == 200
    html = response.content.decode()
    assert 'class="site-a' in html
    assert "css/theme-aurora.css" in html and "theme-aitech" not in html
    assert "data-theme-toggle" in html and 'localStorage.getItem("theme")' in html
    assert "{#" not in html and "{%" not in html  # no leaked template syntax


@pytest.mark.parametrize("prefix", ["", "/en"])
@pytest.mark.parametrize("path", SITE_B_PAGES)
def test_site_b_pages_use_aitech(client_b, prefix, path):
    response = client_b.get(prefix + path)
    assert response.status_code == 200
    html = response.content.decode()
    assert 'class="site-b' in html
    assert "css/theme-aitech.css" in html and "theme-aurora" not in html
    assert "{#" not in html and "{%" not in html
    assert "data-theme-toggle" in html


def test_ids_are_unique_on_search_pages(client_a, client_b):
    for client in (client_a, client_b):
        html = client.get("/search/?q=abc").content.decode()
        ids = re.findall(r'\sid="([^"]+)"', html)
        assert len(ids) == len(set(ids)), ids


# --- Template filters -----------------------------------------------------------------------
def test_reading_time_counts_stream_text():
    assert reading_time(PostPage(body=words(10))) == 1  # never 0
    assert reading_time(PostPage(body=words(220 * 4))) == 4
    nested = [("quote", {"quote": " ".join(["a"] * 440), "attribution": "x"})]
    assert reading_time(PostPage(body=nested)) == 2
    assert reading_time(NovelPage()) == 1  # no body


def test_initials():
    assert initials("Nguyễn Văn An") == "NA"
    assert initials("Aurora") == "AU"
    assert initials("") == ""


def test_reading_time_is_shown_and_translated(client_b):
    vi = client_b.get("/thoi-su/thoi-su-bai-mau/").content.decode()
    en = client_b.get("/en/thoi-su/thoi-su-bai-mau/").content.decode()
    assert "1 phút đọc" in vi
    assert "1 min read" in en


# --- Site B (news) ------------------------------------------------------------------------
def test_news_home_sections(client_b):
    html = client_b.get("/").content.decode()
    assert 'class="ai-cover group"' in html and 'id="feature-h"' in html
    assert 'id="sections"' in html
    assert "/thoi-su/thoi-su-bai-mau/" in html


def test_news_home_cover_story_is_not_repeated_in_latest(client_b, vi):
    category = CategoryPage.objects.get(slug="thoi-su", locale=vi)
    for i in range(3):
        category.add_child(instance=PostPage(title=f"Bài phụ {i}", slug=f"bai-phu-{i}", locale=vi))
    lead = PostPage.objects.get(slug="bai-phu-1", locale=vi)
    lead.is_featured = True
    lead.save_revision().publish()

    response = client_b.get("/")
    assert response.context["lead_post"].pk == lead.pk
    grid = response.context["latest_grid"]
    assert grid and lead.pk not in [p.pk for p in grid]
    assert len(grid) <= 8


def test_news_home_header_is_sticky_and_uses_amber_palette(client_b):
    html = client_b.get("/").content.decode()
    assert 'class="ai-header"' in html
    css = (settings.BASE_DIR / "core/static/css/theme-aitech.css").read_text(encoding="utf-8")
    header_rule = re.search(r"\.ai-header \{([^}]*)\}", css).group(1)
    assert "position: sticky" in header_rule and "top: 0" in header_rule
    assert "--ai-bg: #0d1117" in css and "--ai-accent: #f5b53d" in css


def test_category_page_tabs_and_trending(client_b, vi):
    response = client_b.get("/thoi-su/")
    assert [c.slug for c in response.context["categories"]][:1]
    assert response.context["latest_posts"]
    html = response.content.decode()
    assert re.search(r'class="ai-tab" href="/thoi-su/" aria-current="page"', html)
    other = CategoryPage.objects.filter(locale=vi).exclude(slug="thoi-su").first()
    assert f'href="/{other.slug}/"' in html


def test_post_page_has_toc_hook_byline_and_author_bio(client_b, vi):
    post = PostPage.objects.get(slug="thoi-su-bai-mau", locale=vi)
    post.author = Author.objects.create(name="Trần Thị Bình", bio="Phóng viên công nghệ.")
    post.save_revision().publish()
    html = client_b.get("/thoi-su/thoi-su-bai-mau/").content.decode()
    assert "data-toc-source" in html and "data-toc" in html
    assert ">TB<" in html  # initials avatar
    assert "Phóng viên công nghệ." in html


def test_active_category_in_nav(client_b):
    html = client_b.get("/thoi-su/thoi-su-bai-mau/").content.decode()
    assert re.search(r'class="ai-nav-link" href="/thoi-su/" aria-current="page"', html)


# --- Site A (novel reviews) ------------------------------------------------------------------
def test_blog_home_lists_novels_and_latest_reviews(client_a, novel):
    response = client_a.get("/")
    assert novel in list(response.context["novels"])
    html = response.content.decode()
    assert "au-story" in html and "/truyen/truyen-mau/ky-2/" in html
    assert 'class="au-nav-link" href="/truyen/"' in html  # novel index is in the menu


def test_blog_home_layout_banner_featured_grid_and_shelf(client_a, novel):
    newest = ReviewPage.objects.child_of(novel).live().order_by("-first_published_at").first()
    newest.score = 9
    newest.save_revision().publish()
    novel.overall_score = 8
    novel.save_revision().publish()

    response = client_a.get("/")
    reviews = list(response.context["latest_reviews"])
    assert reviews[0].pk == newest.pk and len(reviews) <= 7
    html = response.content.decode()
    assert 'class="au-banner"' in html and 'data-particles="30"' in html
    # featured review: big seal with an accessible label, then the grid and the shelf
    assert 'class="au-seal au-seal--lg" aria-label="Điểm 9 trên 10"' in html
    assert 'id="latest-reviews"' in html and "Kệ truyện" in html
    # a novel without a cover shows its title set in type, and its score as a seal
    assert '<span class="au-cover__title" aria-hidden="true">' in html
    assert 'aria-label="Điểm 8 trên 10">8</span>' in html


def test_blog_home_english_strings(client_a, novel):
    html = client_a.get("/en/").content.decode()
    assert "Bookshelf" in html and "Kệ truyện" not in html


def test_aurora_css_exposes_tuning_variables():
    css = (settings.BASE_DIR / "core/static/css/theme-aurora.css").read_text(encoding="utf-8")
    for var in ("--au-glass-alpha", "--au-glass-blur", "--au-line-rgb", "--au-line-alpha", "--au-font-serif",
                "--au-hero-position", "--au-hero-veil", "--au-section-bg", "--au-glow-strength", "--au-radius"):
        assert f"{var}:" in css, var
    header_rule = re.search(r"\.au-header \{([^}]*)\}", css).group(1)
    assert "position: sticky" in header_rule and "top: 0" in header_rule
    assert "--au-gold: #d9b36c" in css  # Trăng & Kim gold in dark mode
    assert (settings.BASE_DIR / "docs/aurora-theme.md").exists()


def test_review_card_image_falls_back_to_novel_cover(novel):
    cover = Image.objects.create(title="cover", file=get_test_image_file())
    novel.cover = cover
    novel.save_revision().publish()
    review = ReviewPage.objects.child_of(novel).get(slug="ky-1")
    assert review.card_image == cover
    own = Image.objects.create(title="own", file=get_test_image_file())
    review.cover_override = own
    assert review.card_image == own


def test_novel_index_filters_keep_each_other(client_a):
    html = client_a.get("/truyen/?status=ongoing").content.decode()
    assert 'href="?genre=tien-hiep&amp;status=ongoing"' in html
    assert re.search(r'href="\?status=ongoing"[^>]*aria-current="true"', html)


def test_review_page_reading_progress_and_spoiler(client_a):
    html = client_a.get("/truyen/truyen-mau/ky-2/").content.decode()
    assert "data-reading-progress" in html and "data-reading-target" in html
    assert "Cảnh báo spoiler" in html


def test_custom_background_image_replaces_aurora_art(client_a):
    site = Site.objects.get(hostname="domaina.com")
    theme = ThemeSettings.for_site(site)
    assert "--au-custom-art" not in client_a.get("/").content.decode()
    theme.background_image = Image.objects.create(title="bg", file=get_test_image_file())
    theme.save()
    assert "--au-custom-art: var(--background-image)" in client_a.get("/").content.decode()
