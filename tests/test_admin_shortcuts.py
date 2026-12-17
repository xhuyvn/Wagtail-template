import io

import pytest
from django.core.management import call_command
from django.urls import reverse
from wagtail.contrib.redirects.models import Redirect
from wagtail.models import Page, get_page_models

from core.slugs import AsciiSlugMixin, vi_slugify
from news.models import CategoryPage, PostPage
from novels.models import NovelIndexPage, ReviewPage

ADMIN = "/quan-tri-he-thong/"


@pytest.fixture
def admin_client(client_a, superuser):
    client_a.force_login(superuser)
    return client_a


@pytest.fixture
def category(vi):
    return CategoryPage.objects.get(slug="kinh-te", locale=vi)


# --- ASCII slugs ----------------------------------------------------------------------------
@pytest.mark.parametrize("text, slug", [
    ("Giá vàng quay đầu", "gia-vang-quay-dau"),
    ("Đường Tăng thỉnh kinh", "duong-tang-thinh-kinh"),
    ("Chương 1: Mở đầu", "chuong-1-mo-dau"),
    ("ƯỚC MƠ của Ơn", "uoc-mo-cua-on"),
])
def test_vi_slugify(text, slug):
    assert vi_slugify(text) == slug


def test_unicode_slugs_disabled_in_admin(settings):
    assert settings.WAGTAIL_ALLOW_UNICODE_SLUGS is False


def test_every_page_model_keeps_slugs_ascii():
    ours = [m for m in get_page_models() if m._meta.app_label in {"novels", "news"}]
    assert ours and all(issubclass(m, AsciiSlugMixin) for m in ours)


def test_empty_slug_is_generated_from_vietnamese_title(category):
    post = category.add_child(instance=PostPage(title="Giá vàng quay đầu"))
    assert post.slug == "gia-vang-quay-dau"


def test_typed_unicode_slug_is_transliterated(category):
    post = category.add_child(instance=PostPage(title="Tin", slug="đồng-đô-la"))
    assert post.slug == "dong-do-la"
    assert post.url_path.endswith("/kinh-te/dong-do-la/")


def test_admin_form_saves_ascii_slug(admin_client, category):
    url = reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))
    response = admin_client.post(url, {
        "title": "Giá vàng", "slug": "giá-vàng", "date": "2026-12-17", "body-count": "0",
        "tags": "", "action-publish": "1",
    })
    assert response.status_code == 302, response.context["form"].errors if response.context else ""
    assert PostPage.objects.child_of(category).filter(slug="gia-vang").exists()


def test_fix_slugs_command(category, django_capture_on_commit_callbacks):
    post = category.add_child(instance=PostPage(title="Vàng", slug="vang"))
    post.save_revision().publish()
    # A page saved before this change, with a Vietnamese slug.
    old_path = category.url_path + "vàng-mới/"
    Page.objects.filter(pk=post.pk).update(slug="vàng-mới", url_path=old_path)

    out = io.StringIO()
    call_command("fix_slugs", stdout=out)
    assert "vang-moi" in out.getvalue()
    assert Page.objects.get(pk=post.pk).slug == "vàng-mới"  # dry run changed nothing

    with django_capture_on_commit_callbacks(execute=True):
        call_command("fix_slugs", "--apply", stdout=io.StringIO())
    post = PostPage.objects.get(pk=post.pk)
    assert post.slug == "vang-moi"
    assert post.latest_revision.content["slug"] == "vang-moi"
    assert Redirect.objects.filter(redirect_page=post).exists()


def test_fix_slugs_avoids_sibling_clash(category):
    taken = category.add_child(instance=PostPage(title="A", slug="vang-moi"))
    post = category.add_child(instance=PostPage(title="B", slug="b"))
    Page.objects.filter(pk=post.pk).update(slug="vàng-mới")
    call_command("fix_slugs", "--apply", stdout=io.StringIO())
    assert Page.objects.get(pk=post.pk).slug == "vang-moi-2"
    assert Page.objects.get(pk=taken.pk).slug == "vang-moi"


# --- New episode prefill --------------------------------------------------------------------
def test_next_episode_defaults_continue_from_last(novel):
    last = ReviewPage.objects.child_of(novel).order_by("-episode_number").first()
    defaults = ReviewPage.next_episode_defaults(novel)
    assert defaults["episode_number"] == last.episode_number + 1
    assert defaults["slug"] == f"ky-{last.episode_number + 1}"
    assert defaults["chapter_from"] == last.chapter_to + 1
    assert defaults.get("author") == last.author_id or (last.author_id is None and "author" not in defaults)


def test_next_episode_defaults_count_drafts(novel):
    draft = ReviewPage(title="Nháp", slug="nhap", episode_number=9, chapter_from=1, chapter_to=99)
    novel.add_child(instance=draft)
    draft.unpublish()
    assert ReviewPage.next_episode_defaults(novel)["episode_number"] == 10
    assert ReviewPage.next_episode_defaults(novel)["chapter_from"] == 100


def test_first_episode_defaults(vi):
    from novels.models import NovelPage

    index = NovelIndexPage.objects.get(locale=vi)
    empty = index.add_child(instance=NovelPage(title="Truyện mới"))
    assert ReviewPage.next_episode_defaults(empty) == {"episode_number": 1, "slug": "ky-1"}


def test_new_episode_form_is_prefilled(admin_client, novel):
    expected = ReviewPage.next_episode_defaults(novel)
    response = admin_client.get(reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk)))
    assert response.status_code == 200
    html = response.content.decode()
    assert f'value="{expected["episode_number"]}"' in html
    assert f'value="{expected["slug"]}"' in html
    assert f'value="{expected["chapter_from"]}"' in html


def test_editing_an_episode_keeps_its_own_values(admin_client, novel):
    ky1 = ReviewPage.objects.child_of(novel).get(slug="ky-1")
    html = admin_client.get(reverse("wagtailadmin_pages:edit", args=(ky1.pk,))).content.decode()
    assert 'name="slug"' in html and 'value="ky-1"' in html


# --- Listings, explorer button, dashboard ---------------------------------------------------
def test_novel_listing(admin_client, novel):
    response = admin_client.get(ADMIN + "novels/")
    assert response.status_code == 200
    html = response.content.decode()
    assert novel.title in html
    assert reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk)) in html


def test_post_listing(admin_client, category):
    response = admin_client.get(ADMIN + "posts/")
    assert response.status_code == 200
    assert PostPage.objects.child_of(category).first().title in response.content.decode()


def test_listings_add_button_chooses_parent(admin_client, vi):
    # One novel index in the default locale: straight to the add form.
    index = NovelIndexPage.objects.get(locale=vi)
    response = admin_client.get(reverse("novels:choose_parent"))
    assert response.status_code == 302
    assert response.url == reverse("wagtailadmin_pages:add", args=("novels", "novelpage", index.pk))
    # Several categories: the editor picks one.
    response = admin_client.get(reverse("posts:choose_parent"))
    assert response.status_code == 200
    assert "news.categorypage" in response.content.decode()  # category chooser


def test_explorer_shows_new_episode_button(admin_client, novel):
    html = admin_client.get(reverse("wagtailadmin_explore", args=(novel.get_parent().pk,))).content.decode()
    assert reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk)) in html


def test_dashboard_quick_actions(admin_client, novel):
    html = admin_client.get(ADMIN).content.decode()
    assert 'id="quick-actions' in html or "quick-actions" in html
    assert reverse("novels:choose_parent") in html
    assert reverse("posts:choose_parent") in html
    assert reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk)) in html


def test_dashboard_hides_actions_without_page_permissions(client_a, db):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Permission

    user = get_user_model().objects.create_user("viewer", "viewer@example.com", "pw-123456789")
    user.user_permissions.add(Permission.objects.get(codename="access_admin"))
    client_a.force_login(user)
    html = client_a.get(ADMIN).content.decode()
    assert "quick-novels" not in html
    assert reverse("novels:choose_parent") not in html




def test_english_translations_match_the_dictionary():
    """Guards against makemessages' fuzzy guesses sneaking into the English catalogue."""
    import importlib.util
    from pathlib import Path

    from django.conf import settings
    from django.utils import translation

    spec = importlib.util.spec_from_file_location("fill_en_po", Path(settings.BASE_DIR) / "scripts" / "fill_en_po.py")
    fill = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fill)

    with translation.override("en"):
        wrong = {msgid: translation.gettext(msgid) for msgid, en in fill.EN.items()
                 if translation.gettext(msgid) not in (msgid, en)}
    assert wrong == {}


def test_no_new_episode_shortcut_on_translations(admin_client, superuser, novel, en):
    from novels.wagtail_hooks import can_add_episode

    en_novel = novel.get_translation(en)
    assert can_add_episode(novel, superuser)
    assert not can_add_episode(en_novel, superuser)
    html = admin_client.get(reverse("wagtailadmin_explore", args=(en_novel.get_parent().pk,))).content.decode()
    assert reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", en_novel.pk)) not in html


def test_editor_loads_vietnamese_slug_script(admin_client, category):
    html = admin_client.get(reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))).content.decode()
    assert "js/admin-slug" in html


# --- Site B (news) shortcuts -------------------------------------------------------------
def new_post_url(category):
    return reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))


def test_explorer_shows_new_post_button_on_categories(admin_client, category):
    html = admin_client.get(reverse("wagtailadmin_explore", args=(category.get_parent().pk,))).content.decode()
    assert new_post_url(category) in html


def test_no_new_post_shortcut_on_translated_categories(admin_client, superuser, category, en):
    from news.wagtail_hooks import can_add_post

    en_category = category.get_translation(en)
    assert can_add_post(category, superuser)
    assert not can_add_post(en_category, superuser)
    html = admin_client.get(reverse("wagtailadmin_explore", args=(en_category.get_parent().pk,))).content.decode()
    assert new_post_url(en_category) not in html


def test_dashboard_lists_categories_for_both_sites(admin_client, vi, novel):
    html = admin_client.get(ADMIN).content.decode()
    assert 'data-testid="quick-site-a"' in html and 'data-testid="quick-site-b"' in html
    assert 'data-testid="quick-categories"' in html
    for category in CategoryPage.objects.filter(locale=vi):
        assert new_post_url(category) in html


def test_post_listing_filters_by_category(admin_client, category, vi):
    other = CategoryPage.objects.filter(locale=vi).exclude(pk=category.pk).first()
    mine = PostPage.objects.child_of(category).first()
    theirs = PostPage.objects.child_of(other).first()
    html = admin_client.get(ADMIN + "posts/", {"category": category.pk}).content.decode()
    assert mine.title in html and theirs.title not in html
    html = admin_client.get(ADMIN + "posts/", {"category": [category.pk, other.pk]}).content.decode()
    assert mine.title in html and theirs.title in html
