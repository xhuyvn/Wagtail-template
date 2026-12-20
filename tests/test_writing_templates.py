"""Writing templates (core/writing_templates.py) and responsive images in the front-end templates."""

import re

import pytest
from django.urls import reverse
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file

from core.blocks import ArticleStreamBlock
from core.content_import import ArticleMapper
from core.models import WritingTemplate
from core.writing_templates import STARTER_TEMPLATES, ensure_starter_templates
from news.models import CategoryPage, PostPage
from novels.models import ReviewPage

ADMIN = "/quan-tri-he-thong/"


@pytest.fixture
def admin_client(client_a, superuser):
    client_a.force_login(superuser)
    return client_a


@pytest.fixture
def category(vi):
    return CategoryPage.objects.get(slug="kinh-te", locale=vi)


@pytest.fixture
def review_template(db):
    return WritingTemplate.objects.create(
        name="Test review", kind="review",
        body=[("heading", {"text": "MARKER-REVIEW-HEADING", "level": "h2"}),
              ("paragraph", "<p>MARKER-REVIEW-TEXT</p>")],
    )


@pytest.fixture
def post_template(db):
    return WritingTemplate.objects.create(
        name="Test post", kind="post", body=[("paragraph", "<p>MARKER-POST-TEXT</p>")],
    )


def add_review_url(novel, **params):
    url = reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk))
    return url + ("?" + "&".join(f"{k}={v}" for k, v in params.items()) if params else "")


def add_post_url(category, **params):
    url = reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))
    return url + ("?" + "&".join(f"{k}={v}" for k, v in params.items()) if params else "")


# --- starter templates --------------------------------------------------------------------
def test_setup_sites_created_the_starter_templates(db):
    names = set(WritingTemplate.objects.values_list("name", flat=True))
    assert {spec["name"] for spec in STARTER_TEMPLATES} <= names


def test_starter_templates_are_valid_and_not_overwritten(db):
    template = WritingTemplate.objects.get(name="Tin nhanh")
    template.description = "edited"
    template.save()
    assert ensure_starter_templates() == 0
    assert WritingTemplate.objects.get(name="Tin nhanh").description == "edited"
    for template in WritingTemplate.objects.all():
        ArticleStreamBlock().clean(template.body)  # every starter body passes validation


def test_templates_filter_by_kind(review_template, post_template):
    review_names = set(WritingTemplate.for_kind("review").values_list("name", flat=True))
    assert "Test review" in review_names and "Bài phân tích" in review_names
    assert "Test post" not in review_names


# --- add form -----------------------------------------------------------------------------
def test_add_form_lists_matching_templates(admin_client, novel, review_template, post_template):
    html = admin_client.get(add_review_url(novel)).content.decode()
    assert 'data-testid="writing-templates"' in html
    assert "Test review" in html and "Test post" not in html
    assert f"mau={review_template.pk}" in html


def test_template_prefills_the_body_and_keeps_episode_defaults(admin_client, novel, review_template):
    html = admin_client.get(add_review_url(novel, mau=review_template.pk)).content.decode()
    assert "MARKER-REVIEW-HEADING" in html
    assert "MARKER-REVIEW-TEXT" in html
    assert 'aria-current="true"' in html
    expected = ReviewPage.next_episode_defaults(novel)["episode_number"]
    assert f'name="episode_number" value="{expected}"' in html
    # nothing is saved until the editor presses Save
    assert not ReviewPage.objects.filter(title="").exists()


def test_template_for_another_page_type_is_ignored(admin_client, novel, post_template):
    html = admin_client.get(add_review_url(novel, mau=post_template.pk)).content.decode()
    assert "MARKER-POST-TEXT" not in html


def test_template_does_not_leak_into_the_next_new_page(admin_client, category, post_template):
    assert "MARKER-POST-TEXT" in admin_client.get(add_post_url(category, mau=post_template.pk)).content.decode()
    assert "MARKER-POST-TEXT" not in admin_client.get(add_post_url(category)).content.decode()
    assert "MARKER-POST-TEXT" not in admin_client.get(add_post_url(category, mau="abc")).content.decode()


def test_panel_is_not_shown_when_editing(admin_client, novel):
    episode = ReviewPage.objects.child_of(novel).first()
    html = admin_client.get(reverse("wagtailadmin_pages:edit", args=(episode.pk,))).content.decode()
    assert 'data-testid="writing-templates"' not in html


def test_templates_menu_and_listing(admin_client):
    response = admin_client.get(reverse("wagtailsnippets_core_writingtemplate:list"))
    assert response.status_code == 200
    assert "Review một kỳ" in response.content.decode()


# --- responsive images --------------------------------------------------------------------
@pytest.fixture
def photo(db):
    return Image.objects.create(title="photo", file=get_test_image_file(size=(1800, 1200)))


def test_image_block_renders_picture_with_avif_and_webp(photo):
    block = ArticleStreamBlock().child_blocks["image"]
    html = block.render(block.to_python({"image": photo.pk, "caption": "", "display": "full"}))
    assert "<picture>" in html
    assert 'type="image/avif"' in html
    assert html.count(" 640w") == 2 and html.count(" 1600w") == 2  # avif source + webp img
    assert 'sizes="(min-width: 768px) 720px, 100vw"' in html


def test_gallery_thumbnails_use_caption_as_alt(photo):
    block = ArticleStreamBlock().child_blocks["gallery"]
    value = block.to_python({"title": "", "images": [{"image": photo.pk, "caption": "Canh 1"}]})
    html = block.render(value)
    assert "<picture>" in html and 'alt="Canh 1"' in html
    assert "max-1600x1600" in html  # the lightbox link keeps the large version


def test_post_page_hero_is_responsive(client_b, category, photo):
    post = category.add_child(instance=PostPage(title="Anh test", slug="anh-test", feed_image=photo))
    post.save_revision().publish()
    html = client_b.get(post.url).content.decode()
    assert 'type="image/avif"' in html
    assert "fill-800x400" in html and "fill-1920x960" in html


def test_review_page_hero_keeps_focal_crop(client_a, novel, photo):
    defaults = ReviewPage.next_episode_defaults(novel)
    review = novel.add_child(instance=ReviewPage(
        title="Anh review", slug="anh-review", episode_number=defaults["episode_number"],
        cover_override=photo,
    ))
    review.save_revision().publish()
    html = client_a.get(review.url).content.decode()
    assert "fill-800x350-c50" in html and "fill-1600x700-c50" in html


def test_imported_images_use_a_valid_display_choice(db, superuser, monkeypatch):
    import io

    from PIL import Image as PILImage
    from wagtail_content_import.mappers.converters import ImageConverter

    buffer = io.BytesIO()
    PILImage.new("RGB", (4, 4), "red").save(buffer, "PNG")
    monkeypatch.setattr(ImageConverter, "fetch_image", staticmethod(lambda url: ("anh.png", buffer.getvalue())))
    blocks = ArticleMapper().map([{"type": "image", "value": "https://lh3.googleusercontent.com/anh", "title": ""}], user=superuser)
    image_block = ArticleStreamBlock().child_blocks["image"]
    image_block.clean(image_block.to_python({**blocks[0][1], "image": blocks[0][1]["image"].pk}))


def test_picture_css_keeps_layout(db):
    css = open("core/static/css/app.css", encoding="utf-8").read()
    assert "picture { display: contents; }" in css


# --- "Lưu làm mẫu" (save a page as a template) ---------------------------------------------
@pytest.fixture
def post_with_body(category):
    return category.add_child(instance=PostPage(
        title="Bai mau goc", slug="bai-mau-goc",
        body=[("heading", {"text": "MARKER-SAVED-HEADING", "level": "h2"}),
              ("paragraph", "<p>MARKER-SAVED-TEXT</p>")],
    ))


def save_url(page):
    return reverse("writing_template_from_page", args=(page.pk,))


def test_edit_page_and_explorer_offer_save_as_template(admin_client, post_with_body, category):
    html = admin_client.get(reverse("wagtailadmin_pages:edit", args=(post_with_body.pk,))).content.decode()
    assert save_url(post_with_body) in html
    html = admin_client.get(reverse("wagtailadmin_explore", args=(category.pk,))).content.decode()
    assert save_url(post_with_body) in html
    # not offered for other page types
    html = admin_client.get(reverse("wagtailadmin_pages:edit", args=(category.pk,))).content.decode()
    assert "/mau-bai-viet/tu-trang/" not in html


def test_save_as_template_form_is_prefilled(admin_client, post_with_body):
    html = admin_client.get(save_url(post_with_body)).content.decode()
    assert 'value="Bai mau goc"' in html
    assert '<option value="post" selected>' in html


def test_save_as_template_creates_template_from_the_draft(admin_client, post_with_body):
    draft = post_with_body.get_latest_revision_as_object() if post_with_body.latest_revision_id else post_with_body
    draft.body = list(draft.body.raw_data) + [{"type": "paragraph", "value": "<p>MARKER-DRAFT-ONLY</p>"}]
    draft.save_revision()

    response = admin_client.post(save_url(post_with_body), {"name": "Mau tu bai", "kind": "all", "description": "x"})
    template = WritingTemplate.objects.get(name="Mau tu bai")
    assert response.status_code == 302
    assert response["Location"] == reverse("wagtailsnippets_core_writingtemplate:edit", args=(template.pk,))
    assert template.kind == "all"
    text = str(template.body)
    assert "MARKER-SAVED-HEADING" in text and "MARKER-SAVED-TEXT" in text and "MARKER-DRAFT-ONLY" in text
    # the new template is offered on the add forms of both page types
    assert template in WritingTemplate.for_kind("review")


def test_save_as_template_rejects_a_duplicate_name(admin_client, post_with_body):
    response = admin_client.post(save_url(post_with_body), {"name": "Tin nhanh", "kind": "post"})
    assert response.status_code == 200
    assert WritingTemplate.objects.filter(name="Tin nhanh").count() == 1


def test_suggested_name_is_unique(admin_client, post_with_body):
    WritingTemplate.objects.create(name="Bai mau goc", kind="post")
    html = admin_client.get(save_url(post_with_body)).content.decode()
    assert 'value="Bai mau goc (2)"' in html


def test_save_as_template_needs_permission(client_a, post_with_body, category):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group

    editor = get_user_model().objects.create_user("editor-only", password="x-" + "y" * 20)
    editor.groups.add(Group.objects.get(name="Editors"))  # can edit pages, cannot add snippets
    client_a.force_login(editor)
    before = WritingTemplate.objects.count()
    for page in (post_with_body, category):
        # Wagtail's admin turns PermissionDenied into a redirect to the dashboard with a message
        response = client_a.post(save_url(page), {"name": "Khong duoc", "kind": "all"})
        assert response.status_code == 302 and response["Location"] == ADMIN
    assert WritingTemplate.objects.count() == before


# --- template image and page description ----------------------------------------------------
@pytest.fixture
def cover(db):
    return Image.objects.create(title="cover", file=get_test_image_file(size=(800, 450)))


def test_template_prefills_feature_image_and_description(admin_client, novel, category, cover):
    template = WritingTemplate.objects.create(
        name="Co anh", kind="all", image=cover, page_description="MARKER-PAGE-DESCRIPTION",
        body=[("paragraph", "<p>x</p>")],
    )
    for url, field in ((add_post_url(category, mau=template.pk), "feed_image"),
                       (add_review_url(novel, mau=template.pk), "cover_override")):
        html = admin_client.get(url).content.decode()
        assert "MARKER-PAGE-DESCRIPTION" in html  # search_description on the promote tab
        assert f'name="{field}" value="{cover.pk}"' in html
    # the picker shows a thumbnail, the template note and the page description
    html = admin_client.get(add_post_url(category)).content.decode()
    assert "writing-templates__thumb" in html and "admin-writing-templates.css" in html
    assert "MARKER-PAGE-DESCRIPTION" in html


def test_template_without_image_keeps_the_page_empty(admin_client, category, post_template):
    html = admin_client.get(add_post_url(category, mau=post_template.pk)).content.decode()
    assert 'name="feed_image"' in html
    assert not re.search(r'name="feed_image" value="\d', html)


def test_starter_templates_have_a_page_description(db):
    for spec in STARTER_TEMPLATES:
        assert WritingTemplate.objects.get(name=spec["name"]).page_description == spec["page_description"]
    # an existing starter without one gets it; an edited one keeps the edit
    WritingTemplate.objects.filter(name="Tin nhanh").update(page_description="")
    WritingTemplate.objects.filter(name="Bài phân tích").update(page_description="edited")
    ensure_starter_templates()
    assert WritingTemplate.objects.get(name="Tin nhanh").page_description
    assert WritingTemplate.objects.get(name="Bài phân tích").page_description == "edited"


def test_save_as_template_copies_image_and_description(admin_client, novel, cover):
    episode = ReviewPage.objects.child_of(novel).first().specific
    episode.cover_override = cover
    episode.search_description = "MARKER-EPISODE-DESCRIPTION"
    episode.save_revision()
    admin_client.post(reverse("writing_template_from_page", args=(episode.pk,)),
                      {"name": "Tu ky review", "kind": "review"})
    template = WritingTemplate.objects.get(name="Tu ky review")
    assert template.image == cover
    assert template.page_description == "MARKER-EPISODE-DESCRIPTION"
