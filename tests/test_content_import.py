import io
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from wagtail import hooks

from core.content_import import ArticleMapper, MarkdownPicker, WordPicker, parse_markdown
from news.models import CategoryPage, PostPage
from novels.models import ReviewPage


@pytest.fixture
def admin_client(client_a, superuser):
    client_a.force_login(superuser)
    return client_a


@pytest.fixture
def category(vi):
    return CategoryPage.objects.get(slug="kinh-te", locale=vi)


def types(blocks):
    return [name for name, _value in blocks]


MARKDOWN = """# Giá vàng quay đầu

Mở đầu với **chữ đậm**, *nghiêng* và [một liên kết](https://example.com).

## Diễn biến

- ý một
- ý hai

> Vàng là kênh trú ẩn.
> — Chuyên gia A

https://www.youtube.com/watch?v=dQw4w9WgXcQ

[spoiler: Kết truyện]
Nhân vật chính **thắng**.
[/spoiler]

### Chi tiết nhỏ

![ảnh](https://example.com/a.png)

<script>alert(1)</script>
"""


# --- Mapper -------------------------------------------------------------------------------
def test_markdown_maps_to_article_blocks(db):
    parsed = parse_markdown(MARKDOWN, fallback_title="file-name")
    assert parsed["elements"][0] == {"type": "heading", "value": "Giá vàng quay đầu"}
    blocks = ArticleMapper().map(parsed["elements"][1:])
    assert types(blocks) == ["paragraph", "heading", "paragraph", "quote", "youtube", "spoiler", "heading"]

    intro = blocks[0][1].source
    assert "<b>chữ đậm</b>" in intro and "<i>nghiêng</i>" in intro and 'href="https://example.com"' in intro
    assert blocks[1][1] == {"text": "Diễn biến", "level": "h2"}
    assert "<ul>" in blocks[2][1].source
    assert blocks[3][1] == {"quote": "Vàng là kênh trú ẩn.", "attribution": "Chuyên gia A"}
    assert blocks[4][1] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert blocks[5][1]["summary"] == "Kết truyện"
    assert "<b>thắng</b>" in blocks[5][1]["content"].source
    assert blocks[6][1] == {"text": "Chi tiết nhỏ", "level": "h3"}


def test_markdown_drops_images_and_raw_html(db):
    blocks = ArticleMapper().map(parse_markdown(MARKDOWN)["elements"])
    html = " ".join(getattr(value, "source", str(value)) for _name, value in blocks)
    assert "<script" not in html and "alert" not in html
    assert "example.com/a.png" not in html


def test_markdown_title_falls_back_to_file_name():
    parsed = parse_markdown("Chỉ có nội dung.", fallback_title="ky-3-dai-chien")
    assert parsed["title"] == "ky-3-dai-chien"
    assert parsed["elements"][0]["type"] == "html"


def test_unclosed_spoiler_is_closed_at_the_end(db):
    blocks = ArticleMapper().map([{"type": "html", "value": "<p>[spoiler]</p><p>Bí mật</p>"}])
    assert types(blocks) == ["spoiler"]
    assert blocks[0][1]["summary"] == "Spoiler"


def test_gt_paragraph_becomes_quote(db):
    # Google Docs / Word have no blockquote style: a paragraph starting with ">" is a quote.
    blocks = ArticleMapper().map([{"type": "html", "value": "<p>&gt; Câu nói hay</p>"}])
    assert blocks == [("quote", {"quote": "Câu nói hay", "attribution": ""})]


def test_non_youtube_link_stays_text(db):
    blocks = ArticleMapper().map([{"type": "html", "value": "<p>https://vimeo.com/123</p>"}])
    assert types(blocks) == ["paragraph"]


def test_deep_headings_become_h4(db):
    blocks = ArticleMapper().map([{"type": "html", "value": "<h5>Nhỏ</h5><h6>Nhỏ hơn</h6>"}])
    assert [value["level"] for _name, value in blocks] == ["h4", "h4"]


def test_google_image_is_imported(db, superuser, monkeypatch):
    from PIL import Image as PILImage
    from wagtail_content_import.mappers.converters import ImageConverter

    buffer = io.BytesIO()
    PILImage.new("RGB", (4, 4), "red").save(buffer, "PNG")
    monkeypatch.setattr(ImageConverter, "fetch_image", staticmethod(lambda url: ("anh.png", buffer.getvalue())))
    blocks = ArticleMapper().map([{"type": "image", "value": "https://lh3.googleusercontent.com/anh", "title": ""}], user=superuser)
    assert types(blocks) == ["image"]
    assert blocks[0][1]["image"].pk


def test_unreachable_image_is_skipped(db, superuser, monkeypatch):
    from wagtail_content_import.mappers.converters import ImageConverter

    monkeypatch.setattr(ImageConverter, "fetch_image", staticmethod(lambda url: None))
    blocks = ArticleMapper().map([{"type": "image", "value": "https://lh3.googleusercontent.com/x"}, {"type": "html", "value": "<p>Chữ</p>"}],
                                 user=superuser)
    assert types(blocks) == ["paragraph"]


# --- Word (.docx) -------------------------------------------------------------------------
def make_docx(*paragraphs):
    import docx

    document = docx.Document()
    for style, text in paragraphs:
        document.add_paragraph(text, style=style)
    out = io.BytesIO()
    document.save(out)
    return SimpleUploadedFile("bai.docx", out.getvalue(),
                              content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def test_word_document_is_parsed(db):
    upload = make_docx(
        ("Heading 1", "Đại chiến phần 3"),
        ("Normal", "Đoạn mở đầu."),
        ("Heading 2", "Diễn biến"),
        ("Normal", "> Ta sẽ trở lại."),
        ("Normal", "— Nhân vật chính"),
        ("Normal", "https://youtu.be/dQw4w9WgXcQ"),
        ("Normal", "[spoiler]"),
        ("Normal", "Kết cục bất ngờ."),
        ("Normal", "[/spoiler]"),
    )
    page = PostPage()
    page.update_from_import(WordPicker().read(upload), user=None)
    assert page.title == "Đại chiến phần 3"
    assert page.slug == "dai-chien-phan-3"
    assert [block.block_type for block in page.body] == ["paragraph", "heading", "quote", "youtube", "spoiler"]
    assert page.body[2].value["attribution"] == "Nhân vật chính"


def test_import_keeps_the_slug_of_an_existing_page(category):
    post = PostPage.objects.child_of(category).first()
    old_slug = post.slug
    post.update_from_import(parse_markdown("# Tiêu đề mới\n\nNội dung."), user=None)
    assert post.title == "Tiêu đề mới"
    assert post.slug == old_slug


# --- Admin ----------------------------------------------------------------------------------
def test_import_buttons_on_article_pages_only(admin_client, category, novel):
    html = admin_client.get(reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))).content.decode()
    assert "Import from Word (.docx)" in html and "Import from Markdown (.md)" in html
    assert "Import from Google Docs" not in html  # not configured
    html = admin_client.get(reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk))).content.decode()
    assert "Import from Markdown (.md)" in html
    index = novel.get_parent()
    html = admin_client.get(reverse("wagtailadmin_pages:add", args=("novels", "novelpage", index.pk))).content.decode()
    assert "Import from" not in html


def test_google_docs_button_when_configured(admin_client, category, settings):
    settings.WAGTAILCONTENTIMPORT_GOOGLE_OAUTH_CLIENT_CONFIG = '{"web": {"client_id": "id.apps.googleusercontent.com", "project_id": "p"}}'
    settings.WAGTAILCONTENTIMPORT_GOOGLE_PICKER_API_KEY = "test-key"
    html = admin_client.get(reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))).content.decode()
    assert "Import from Google Docs" in html


def test_upload_pickers_are_registered():
    names = [picker.name for picker in (fn() for fn in hooks.get_hooks("register_content_import_picker")) if picker]
    assert "word" in names and "markdown" in names


def test_markdown_upload_prefills_new_post(admin_client, category):
    url = reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))
    upload = SimpleUploadedFile("bai.md", MARKDOWN.encode(), content_type="text/markdown")
    response = admin_client.post(url, {MarkdownPicker.field_name: upload})
    assert response.status_code == 200
    html = response.content.decode()
    assert 'value="Giá vàng quay đầu"' in html
    assert 'value="gia-vang-quay-dau"' in html
    assert json.dumps("Vàng là kênh trú ẩn.")[1:-1] in html  # body is JSON in the form
    # Nothing is saved until the editor presses Save/Publish.
    assert not PostPage.objects.filter(title="Giá vàng quay đầu").exists()


def test_markdown_upload_into_new_episode_keeps_prefill(admin_client, novel):
    url = reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk))
    expected = ReviewPage.next_episode_defaults(novel)
    upload = SimpleUploadedFile("ky.md", "# Đại chiến\n\nBody marker episode-body-1.".encode(), content_type="text/markdown")
    html = admin_client.post(url, {MarkdownPicker.field_name: upload}).content.decode()
    assert 'value="Đại chiến"' in html
    assert f'value="{expected["slug"]}"' in html
    assert f'value="{expected["episode_number"]}"' in html
    assert "episode-body-1" in html  # rich text is JSON in JSON, so check an ASCII marker


def test_markdown_upload_on_edit_does_not_save(admin_client, novel):
    episode = ReviewPage.objects.child_of(novel).get(slug="ky-1")
    url = reverse("wagtailadmin_pages:edit", args=(episode.pk,))
    upload = SimpleUploadedFile("ky.md", "# Tên mới\n\nBody marker edit-body-2.".encode(), content_type="text/markdown")
    html = admin_client.post(url, {MarkdownPicker.field_name: upload}).content.decode()
    assert 'value="Tên mới"' in html and "edit-body-2" in html
    episode.refresh_from_db()
    assert episode.title != "Tên mới" and episode.slug == "ky-1"


def test_broken_word_file_shows_an_error(admin_client, category):
    url = reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))
    upload = SimpleUploadedFile("hong.docx", b"not a zip", content_type="application/octet-stream")
    response = admin_client.post(url, {WordPicker.field_name: upload})
    assert response.status_code == 302
    messages = [str(m) for m in response.wsgi_request._messages]
    assert any("hong.docx" in m for m in messages)


def test_documented_sample_imports_as_described(db):
    from pathlib import Path

    from django.conf import settings

    sample = (Path(settings.BASE_DIR) / "docs" / "samples" / "review-episode.md").read_text(encoding="utf-8")
    page = ReviewPage()
    page.update_from_import(parse_markdown(sample, fallback_title="review-episode"), user=None)
    assert page.title == "Đại chiến phần 3"
    assert [block.block_type for block in page.body] == [
        "paragraph", "heading", "paragraph", "quote", "youtube", "heading", "heading", "paragraph",
        "heading", "paragraph", "spoiler", "heading", "paragraph",
    ]
    assert page.body[3].value["attribution"] == "Lời sư phụ, chương 52"
    assert page.body[10].value["summary"] == "Kết chương 60"


def test_dash_line_after_quote_is_its_source_only_once(db):
    blocks = ArticleMapper().map([{"type": "html", "value":
        "<p>&gt; Câu nói</p><p>— Tác giả</p><p>— Dòng thoại thường</p>"}])
    assert blocks[0] == ("quote", {"quote": "Câu nói", "attribution": "Tác giả"})
    assert types(blocks) == ["quote", "paragraph"]
