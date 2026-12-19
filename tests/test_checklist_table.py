"""Checklist and table blocks in the article body (core/blocks.py)."""

import io
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from wagtail.contrib.table_block.blocks import TableBlock
from wagtail_localize.segments import StringSegmentValue
from wagtail_localize.segments.extract import extract_segments
from wagtail_localize.segments.ingest import ingest_segments

from core.blocks import ArticleStreamBlock, ArticleTableBlock, ChecklistBlock, table_value
from core.content_import import ArticleMapper, WordPicker, parse_markdown
from news.models import CategoryPage, PostPage

TABLE = table_value([["Tên", "Giá"], ["Vàng SJC", "80 triệu"], ["Nhẫn", ""]], caption="Bảng giá")
CHECKLIST = {
    "title": "Trước khi đọc",
    "items": [{"text": "Đọc tập 1", "checked": True}, {"text": "Xem trailer", "checked": False}],
}


@pytest.fixture
def admin_client(client_a, superuser):
    client_a.force_login(superuser)
    return client_a


@pytest.fixture
def category(vi):
    return CategoryPage.objects.get(slug="kinh-te", locale=vi)


def render(name, value):
    block = ArticleStreamBlock().child_blocks[name]
    return block.render(block.to_python(block.get_prep_value(block.normalize(value))))


def test_article_body_offers_checklist_and_table():
    children = ArticleStreamBlock().child_blocks
    assert isinstance(children["checklist"], ChecklistBlock)
    assert isinstance(children["table"], TableBlock)


def test_checklist_renders_ticked_and_open_items():
    html = render("checklist", CHECKLIST)
    assert 'class="article-checklist"' in html
    assert "Trước khi đọc" in html
    assert html.count("is-done") == 1
    assert "✓" in html
    assert "Xem trailer" in html


def test_table_renders_header_and_caption():
    html = render("table", TABLE)
    assert '<div class="article-table">' in html
    assert "<thead>" in html and "Tên" in html
    assert "<caption>Bảng giá</caption>" in html
    assert "Vàng SJC" in html


def test_table_cells_escape_html():
    html = render("table", table_value([["A"], ["<script>alert(1)</script>"]]))
    assert "<script>" not in html


def test_table_segments_round_trip():
    block = ArticleTableBlock()
    segments = block.get_translatable_segments(TABLE)
    assert {s.path for s in segments} == {"caption", "cell-0-0", "cell-0-1", "cell-1-0", "cell-1-1", "cell-2-0"}
    english = {"caption": "Price list", "cell-0-0": "Name", "cell-0-1": "Price",
               "cell-1-0": "SJC gold", "cell-1-1": "80 million", "cell-2-0": "Ring"}
    translated = block.restore_translated_segments(
        TABLE, [StringSegmentValue(path, english[path]) for path in english]
    )
    assert translated["data"] == [["Name", "Price"], ["SJC gold", "80 million"], ["Ring", ""]]
    assert translated["table_caption"] == "Price list"
    assert TABLE["data"][0][0] == "Tên"  # the source value is untouched


def test_page_with_checklist_and_table_translates(category, en):
    page = category.add_child(instance=PostPage(
        title="Bang va danh sach", slug="bang-va-danh-sach",
        body=[("checklist", CHECKLIST), ("table", TABLE)],
    ))
    segments = extract_segments(page)
    texts = {s.string.render_text() for s in segments if isinstance(s, StringSegmentValue)}
    assert {"Đọc tập 1", "Xem trailer", "Trước khi đọc", "Vàng SJC", "Bảng giá"} <= texts

    english = {"Đọc tập 1": "Read part 1", "Vàng SJC": "SJC gold", "Bảng giá": "Price list"}
    translated_segments = []
    for segment in segments:
        if isinstance(segment, StringSegmentValue) and segment.string.render_text() in english:
            segment = StringSegmentValue(segment.path, english[segment.string.render_text()])
        translated_segments.append(segment)

    translation = page.copy_for_translation(en)
    ingest_segments(page, translation, page.locale, en, translated_segments)
    checklist, table = translation.body[0].value, translation.body[1].value
    assert checklist["items"][0]["text"] == "Read part 1"
    assert checklist["items"][0]["checked"] is True
    assert table["data"][1][0] == "SJC gold"
    assert table["table_caption"] == "Price list"


def test_post_editor_loads_table_widget(admin_client, category):
    html = admin_client.get(
        reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))
    ).content.decode()
    assert "table_block" in html
    assert json.dumps("Danh sách kiểm")[1:-1] in html  # block labels are JSON in the form


# --- importing ---------------------------------------------------------------------------
MARKDOWN = """# Bai co bang

| Ten | Gia |
|-----|-----|
| Vang | 80 |
| Bac | 1 |

- [x] Doc tap 1
- [ ] Xem trailer

Ghi chu.

- mot
- [ ] hai

[spoiler]
| A | B |
|---|---|
| 1 | 2 |
[/spoiler]
"""


def test_markdown_tables_and_task_lists(db):
    blocks = ArticleMapper().map(parse_markdown(MARKDOWN)["elements"])
    names = [name for name, _value in blocks]
    assert names == ["heading", "table", "checklist", "paragraph", "spoiler"]
    table = dict(blocks)["table"]
    assert table["data"] == [["Ten", "Gia"], ["Vang", "80"], ["Bac", "1"]]
    assert table["first_row_is_table_header"] is True
    checklist = dict(blocks)["checklist"]
    assert checklist["items"] == [{"text": "Doc tap 1", "checked": True},
                                  {"text": "Xem trailer", "checked": False}]
    # A list with only some "[ ]" items stays a normal list.
    assert "[ ] hai</li>" in dict(blocks)["paragraph"].source
    # Spoilers hold rich text only, so the table becomes lines there.
    assert "A | B" in dict(blocks)["spoiler"]["content"].source


def test_word_table_becomes_table_block(db):
    import docx

    document = docx.Document()
    document.add_heading("Bai co bang", level=1)
    table = document.add_table(rows=2, cols=2)
    for r, row in enumerate([["Ten", "Gia"], ["Vang", "80"]]):
        for c, text in enumerate(row):
            table.cell(r, c).text = text
    out = io.BytesIO()
    document.save(out)
    upload = SimpleUploadedFile("bang.docx", out.getvalue())

    page = PostPage()
    page.update_from_import(WordPicker().read(upload), user=None)
    assert [block.block_type for block in page.body] == ["table"]
    assert page.body[0].value["data"] == [["Ten", "Gia"], ["Vang", "80"]]


def test_table_drops_trailing_empty_rows_and_columns():
    value = table_value([["Ten", "Gia", ""], ["Vang", "80", ""], ["", "", ""]])
    html = render("table", value)
    assert html.count("<tr>") == 2
    assert html.count("<th scope") == 2
    assert html.count("<td") == 2
    assert value["data"][2] == ["", "", ""]  # the stored value is untouched
