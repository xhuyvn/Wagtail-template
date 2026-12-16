import re

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from wagtail.embeds.blocks import EmbedValue
from wagtail.models import Page, Site

from core.blocks import YouTubeBlock, youtube_video_id
from core.models import ThemeSettings
from news.models import CategoryPage, PostPage
from novels.models import NovelPage, ReviewPage

pytestmark = pytest.mark.django_db


def template_names(response):
    return {t.name for t in response.templates if t.name}


# --- Multi-site template sets ---------------------------------------------------
def test_each_host_uses_its_template_set(client_a, client_b):
    ra = client_a.get("/")
    rb = client_b.get("/")
    assert ra.status_code == 200 and rb.status_code == 200
    assert "site_a/base.html" in template_names(ra)
    assert "site_a/novels/blog_home_page.html" in template_names(ra)
    assert "site_b/base.html" in template_names(rb)
    assert "site_b/news/news_home_page.html" in template_names(rb)
    assert not any(n.startswith("site_b/") for n in template_names(ra))


def test_template_set_falls_back_to_default(client_b):
    site = Site.objects.get(hostname="domainb.com")
    theme = ThemeSettings.for_site(site)
    theme.template_set = ""
    theme.save()
    response = client_b.get("/")
    assert "default/base.html" in template_names(response)
    assert "default/page.html" in template_names(response)


# --- Languages -------------------------------------------------------------------
def test_root_is_vietnamese_and_en_prefix_is_english(client_a):
    vi = client_a.get("/")
    en = client_a.get("/en/")
    assert vi.status_code == 200 and en.status_code == 200
    assert '<html lang="vi"' in vi.content.decode()
    assert '<html lang="en"' in en.content.decode()
    assert vi.context["page"].locale.language_code == "vi"
    assert en.context["page"].locale.language_code == "en"
    # UI strings are translated
    assert "Kỳ review mới" in vi.content.decode()
    assert "Latest reviews" in en.content.decode()


def test_hreflang_and_x_default(client_a):
    html = client_a.get("/truyen/truyen-mau/ky-1/").content.decode()
    assert '<link rel="alternate" hreflang="vi" href="https://domaina.com/truyen/truyen-mau/ky-1/">' in html
    assert '<link rel="alternate" hreflang="en" href="https://domaina.com/en/truyen/truyen-mau/ky-1/">' in html
    assert '<link rel="alternate" hreflang="x-default" href="https://domaina.com/truyen/truyen-mau/ky-1/">' in html
    assert '<link rel="canonical" href="https://domaina.com/truyen/truyen-mau/ky-1/">' in html


def test_hreflang_only_lists_published_translations(client_a, en, novel):
    review_en = ReviewPage.objects.get(slug="ky-1", locale=en)
    review_en.unpublish()
    html = client_a.get("/truyen/truyen-mau/ky-1/").content.decode()
    assert '<link rel="alternate" hreflang="en"' not in html
    assert '<link rel="alternate" hreflang="vi"' in html
    assert '<link rel="alternate" hreflang="x-default"' in html


def test_language_switcher_falls_back_to_home_without_translation(client_b, vi):
    category = CategoryPage.objects.get(slug="thoi-su", locale=vi)
    post = PostPage(title="Chỉ có tiếng Việt", slug="chi-tieng-viet")
    category.add_child(instance=post)
    post.save_revision().publish()

    html = client_b.get("/thoi-su/chi-tieng-viet/").content.decode()
    en_link = re.search(r'<a href="([^"]+)" hreflang="en"', html).group(1)
    assert en_link == "/en/"  # English home page of the SAME site


def test_language_switcher_links_to_translation(client_a):
    html = client_a.get("/truyen/truyen-mau/").content.decode()
    en_link = re.search(r'<a href="([^"]+)" hreflang="en"', html).group(1)
    assert en_link == "/en/truyen/truyen-mau/"


def test_language_switcher_keeps_path_for_non_page_views(client_a):
    html = client_a.get("/search/?q=abc").content.decode()
    en_link = re.search(r'<a href="([^"]+)" hreflang="en"', html).group(1)
    assert en_link == "/en/search/?q=abc"


# --- Theme settings ----------------------------------------------------------------
@pytest.mark.parametrize("value", ["red", "#fff", "#12345G", "#123456;}", "#1234567", "1d4ed8", "url(x)"])
def test_color_validator_rejects_invalid_values(value):
    site = Site.objects.get(hostname="domaina.com")
    theme = ThemeSettings.for_site(site)
    theme.primary_color = value
    with pytest.raises(ValidationError) as exc:
        theme.full_clean()
    assert "primary_color" in exc.value.message_dict


def test_color_validator_accepts_hex():
    site = Site.objects.get(hostname="domaina.com")
    theme = ThemeSettings.for_site(site)
    theme.primary_color = "#A1b2C3"
    theme.full_clean()


def test_css_variables_rendered(client_a):
    html = client_a.get("/").content.decode()
    assert "--primary-color: #b8893c;" in html  # Aurora gold, set by setup_sites


# --- Review pages --------------------------------------------------------------------
def test_duplicate_episode_number_rejected_for_new_page(novel):
    page = ReviewPage(title="Trùng", slug="trung", episode_number=1)
    page._validation_parent = novel  # set by ReviewPageForm in the admin
    with pytest.raises(ValidationError) as exc:
        page.clean()
    assert "episode_number" in exc.value.message_dict


def test_duplicate_episode_number_rejected_for_existing_page(novel):
    ky2 = ReviewPage.objects.child_of(novel).get(slug="ky-2")
    ky2.episode_number = 1
    with pytest.raises(ValidationError):
        ky2.clean()


def test_same_episode_number_allowed_in_other_novel(novel):
    other = NovelPage(title="Truyện khác", slug="truyen-khac")
    novel.get_parent().add_child(instance=other)
    page = ReviewPage(title="Kỳ 1", slug="ky-1", episode_number=1)
    page._validation_parent = other
    page.clean()  # no error


def test_admin_form_passes_parent_to_clean(novel):
    form_class = ReviewPage.get_edit_handler().get_form_class()
    form = form_class(
        data={"title": "Trùng", "slug": "trung", "episode_number": "2", "date": "2026-01-01",
              "body-count": "0"},
        instance=ReviewPage(), parent_page=novel, for_user=None,
    )
    assert not form.is_valid()
    assert "episode_number" in form.errors


def test_toc_and_episode_navigation_order(client_a, novel):
    for n in (4, 3):  # create out of order
        page = ReviewPage(title=f"Kỳ {n}", slug=f"ky-{n}", episode_number=n, chapter_from=n * 10, chapter_to=n * 10 + 9)
        novel.add_child(instance=page)
        page.save_revision().publish()

    assert [r.episode_number for r in novel.get_reviews()] == [1, 2, 3, 4]
    ky3 = ReviewPage.objects.child_of(novel).get(slug="ky-3")
    assert ky3.get_previous_episode().episode_number == 2
    assert ky3.get_next_episode().episode_number == 4
    assert ReviewPage.objects.child_of(novel).get(slug="ky-1").get_previous_episode() is None

    html = client_a.get("/truyen/truyen-mau/").content.decode()
    toc = html[html.index('data-testid="toc"'):]
    positions = [toc.index(f"/truyen/truyen-mau/ky-{n}/") for n in (1, 2, 3, 4)]
    assert positions == sorted(positions)

    html = client_a.get("/truyen/truyen-mau/ky-3/").content.decode()
    nav = html[html.index('data-testid="episode-nav"'):]
    assert re.search(r'rel="prev"[^>]*href="/truyen/truyen-mau/ky-2/"', nav)
    assert re.search(r'rel="next"[^>]*href="/truyen/truyen-mau/ky-4/"', nav)
    assert "Truyện mẫu — Kỳ 3 (chương 30–39)" in html


def test_json_ld_book_and_review(client_a):
    novel_html = client_a.get("/truyen/truyen-mau/").content.decode()
    assert '"@type": "Book"' in novel_html
    review_html = client_a.get("/truyen/truyen-mau/ky-1/").content.decode()
    assert '"@type": "Review"' in review_html
    assert '"reviewRating"' in review_html


# --- RSS ------------------------------------------------------------------------------
def test_novel_feed_only_published_and_current_language(client_a, novel, en):
    ReviewPage.objects.child_of(novel).get(slug="ky-2").unpublish()
    draft = ReviewPage(title="Bản nháp", slug="ban-nhap", episode_number=9, live=False)
    novel.add_child(instance=draft)

    vi_feed = client_a.get("/truyen/truyen-mau/feed/")
    assert vi_feed.status_code == 200
    body = vi_feed.content.decode()
    assert "<language>vi</language>" in body
    assert "/truyen/truyen-mau/ky-1/" in body
    assert "/truyen/truyen-mau/ky-2/" not in body
    assert "ban-nhap" not in body
    assert "/en/" not in body

    en_body = client_a.get("/en/truyen/truyen-mau/feed/").content.decode()
    assert "<language>en</language>" in en_body
    assert "https://domaina.com/en/truyen/truyen-mau/ky-1/" in en_body
    assert "https://domaina.com/truyen/" not in en_body


def test_site_feed_and_atom(client_a):
    assert client_a.get("/feed/").status_code == 200
    atom = client_a.get("/feed/atom/")
    assert atom.status_code == 200 and "http://www.w3.org/2005/Atom" in atom.content.decode()


# --- YouTube block --------------------------------------------------------------------
@pytest.mark.parametrize("url", [
    "https://vimeo.com/123456",
    "https://www.dailymotion.com/video/x7tgad0",
    "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
    "javascript:alert(1)",
])
def test_youtube_block_rejects_non_youtube(url):
    with pytest.raises(ValidationError):
        YouTubeBlock().clean(EmbedValue(url))


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://m.youtube.com/watch?v=dQw4w9WgXcQ&t=10",
])
def test_youtube_ids(url):
    assert youtube_video_id(url) == "dQw4w9WgXcQ"


# --- Caching headers ------------------------------------------------------------------
def test_anonymous_page_is_publicly_cacheable(client_a):
    assert client_a.get("/").headers["Cache-Control"] == "public, max-age=0, s-maxage=300"


def test_logged_in_request_is_private(client_a, superuser):
    client_a.force_login(superuser)
    response = client_a.get("/")
    assert response.status_code == 200
    assert "private" in response.headers["Cache-Control"]
    assert "no-store" in response.headers["Cache-Control"]


def test_search_is_private(client_a):
    assert "private" in client_a.get("/search/?q=x").headers["Cache-Control"]


# --- Admin --------------------------------------------------------------------------------
def test_default_admin_path_is_404_everywhere(client_a, client_b):
    assert client_a.get("/admin/").status_code == 404
    assert client_b.get("/admin/").status_code == 404
    assert client_a.get("/django-admin/").status_code == 404


def test_admin_only_on_admin_host(client_a, client_b):
    assert client_a.get("/quan-tri-he-thong/login/").status_code == 200
    assert client_b.get("/quan-tri-he-thong/login/").status_code == 404
    assert client_b.get("/quan-tri-he-thong/").status_code == 404


def test_axes_locks_after_failed_logins(superuser, settings):
    client = Client(HTTP_HOST="domaina.com", REMOTE_ADDR="203.0.113.7")
    url = "/quan-tri-he-thong/login/"
    # N-1 failures: the login form is simply re-rendered with an error.
    for _ in range(settings.AXES_FAILURE_LIMIT - 1):
        r = client.post(url, {"username": "admin", "password": "wrong"})
        assert r.status_code == 200
    # The N-th failure locks the (user, IP) pair.
    r = client.post(url, {"username": "admin", "password": "wrong"})
    assert r.status_code == 429
    # Even the correct password is refused while locked out
    r = client.post(url, {"username": "admin", "password": "correct-horse-battery"})
    assert r.status_code == 429
    # A different IP is not locked (lock is on the user + IP pair)
    other = Client(HTTP_HOST="domaina.com", REMOTE_ADDR="198.51.100.9")
    r = other.post(url, {"username": "admin", "password": "correct-horse-battery"})
    assert r.status_code == 302


def test_axes_uses_cf_connecting_ip(superuser, settings):
    client = Client(HTTP_HOST="domaina.com", REMOTE_ADDR="172.18.0.2")  # Traefik's IP
    url = "/quan-tri-he-thong/login/"
    for _ in range(settings.AXES_FAILURE_LIMIT + 1):
        client.post(url, {"username": "admin", "password": "wrong"}, HTTP_CF_CONNECTING_IP="203.0.113.50")
    # Same proxy IP, other real client -> not locked
    r = client.post(url, {"username": "admin", "password": "correct-horse-battery"},
                    HTTP_CF_CONNECTING_IP="203.0.113.51")
    assert r.status_code == 302


# --- Misc endpoints -------------------------------------------------------------------
def test_healthz_bypasses_host_validation():
    r = Client(HTTP_HOST="127.0.0.1:8000").get("/healthz/")
    assert r.status_code == 200 and r.content == b"ok"


def test_www_redirects_to_apex():
    r = Client(HTTP_HOST="www.domainb.com").get("/thoi-su/?page=2")
    assert r.status_code == 301
    assert r["Location"] == "http://domainb.com/thoi-su/?page=2"


def test_robots_and_sitemap_per_site(client_a, client_b):
    assert "Sitemap: https://domainb.com/sitemap.xml" in client_b.get("/robots.txt").content.decode()
    sitemap_a = client_a.get("/sitemap.xml").content.decode()
    assert "https://domaina.com/truyen/truyen-mau/" in sitemap_a
    assert "https://domaina.com/en/truyen/truyen-mau/" in sitemap_a
    assert "domainb.com" not in sitemap_a


def test_search_filters_by_site_and_language(client_a, client_b):
    r = client_b.get("/search/?q=Bài mẫu")
    results = list(r.context["results"])
    assert results, "expected at least one search hit on site B"
    assert all(p.locale.language_code == "vi" for p in results)
    root_b = Site.objects.get(hostname="domainb.com").root_page
    assert all(Page.objects.get(pk=p.pk).is_descendant_of(root_b) for p in results)
    assert not list(client_a.get("/search/?q=Bài mẫu").context["results"])
