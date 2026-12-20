"""Security fixes from the MVP1 review (docs/security-review.md)."""
import pytest
from wagtail.models import PageViewRestriction
from wagtail_content_import.mappers.converters import ImageConverter

from core.content_import import ArticleMapper, is_allowed_image_url
from core.views import MAX_QUERY_LENGTH


# --- A01 / A05: a restricted page must never be cached by Cloudflare ----------------------
def test_password_protected_page_is_private(client_a, novel):
    PageViewRestriction.objects.create(page=novel, restriction_type="password", password="bi-mat")
    form = client_a.get("/truyen/truyen-mau/")
    assert "private" in form.headers["Cache-Control"] and "no-store" in form.headers["Cache-Control"]
    # child pages inherit the restriction
    child = client_a.get("/truyen/truyen-mau/ky-2/")
    assert "private" in child.headers["Cache-Control"]
    # an open page is still cacheable
    assert client_a.get("/").headers["Cache-Control"].startswith("public")


def test_login_restricted_page_is_private(client_a, novel, superuser):
    PageViewRestriction.objects.create(page=novel, restriction_type="login")
    client_a.force_login(superuser)
    response = client_a.get("/truyen/truyen-mau/")
    assert response.status_code == 200
    assert "private" in response.headers["Cache-Control"]


# --- A10: content import only fetches images from Google's image host --------------------
@pytest.mark.parametrize("url", [
    "https://lh3.googleusercontent.com/abc",
    "https://lh7-rt.googleusercontent.com/docsz/abc?key=1",
])
def test_google_image_hosts_allowed(url):
    assert is_allowed_image_url(url)


@pytest.mark.parametrize("url", [
    "http://lh3.googleusercontent.com/abc",            # not https
    "https://169.254.169.254/latest/meta-data/",        # cloud metadata
    "https://localhost/x", "https://db:5432/", "https://redis/",
    "https://googleusercontent.com.evil.example/x",     # suffix trick
    "https://lh3.googleusercontent.com@evil.example/x",  # userinfo trick
    "https://lh3.googleusercontent.com:8080/x",         # odd port
    "file:///etc/passwd", "", None, "https://[::1",
])
def test_other_image_urls_refused(url):
    assert not is_allowed_image_url(url)


def test_refused_image_url_is_never_fetched(db, superuser, monkeypatch):
    def boom(url):
        raise AssertionError(f"fetched {url}")

    monkeypatch.setattr(ImageConverter, "fetch_image", staticmethod(boom))
    blocks = ArticleMapper().map(
        [{"type": "image", "value": "http://169.254.169.254/"}, {"type": "html", "value": "<p>Chữ</p>"}],
        user=superuser,
    )
    assert [name for name, _ in blocks] == ["paragraph"]


# --- A04 / DoS: search query length is bounded --------------------------------------------
def test_search_query_is_cut(db, client_a):
    response = client_a.get("/search/", {"q": "a" * 5000})
    assert response.status_code == 200
    assert len(response.context["query"]) == MAX_QUERY_LENGTH


# --- A01: admin only on the admin host, behind its own path --------------------------------
def test_admin_login_not_on_other_hosts(db, client_b, settings):
    assert client_b.get(f"/{settings.ADMIN_URL}login/").status_code == 404


def test_robots_does_not_reveal_admin_url(db, client_a, settings):
    body = client_a.get("/robots.txt").content.decode()
    assert settings.ADMIN_URL.strip("/") not in body
    assert "Disallow: /search/" in body
