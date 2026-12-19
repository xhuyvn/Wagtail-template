"""Custom Draftail features (core/rich_text.py): highlight, callout box, word count."""

import json
import re

import pytest
from django.urls import reverse
from wagtail.admin.rich_text.converters.contentstate import ContentstateConverter
from wagtail.rich_text import features as feature_registry

from core.blocks import ArticleStreamBlock, SpoilerBlock
from core.content_import import PARAGRAPH_FEATURES
from core.rich_text import ARTICLE_FEATURES, SPOILER_FEATURES
from news.models import CategoryPage

SAMPLE_HTML = (
    '<h4>Small heading</h4>'
    '<p>Plain <mark>highlighted</mark> <s>gone</s> <code>x = 1</code> H<sub>2</sub>O m<sup>2</sup></p>'
    '<blockquote>A quoted line</blockquote>'
    '<div class="callout">Remember this</div>'
)


@pytest.fixture
def admin_client(client_a, superuser):
    client_a.force_login(superuser)
    return client_a


def test_custom_features_are_registered():
    assert feature_registry.get_editor_plugin("draftail", "mark") is not None
    assert feature_registry.get_editor_plugin("draftail", "callout") is not None
    assert feature_registry.get_editor_plugin("draftail", "wordcount") is not None


def test_every_article_feature_exists():
    for name in ARTICLE_FEATURES + SPOILER_FEATURES:
        assert feature_registry.get_editor_plugin("draftail", name) is not None, name


def test_article_blocks_use_the_shared_lists():
    paragraph = ArticleStreamBlock().child_blocks["paragraph"]
    assert paragraph.features == ARTICLE_FEATURES
    assert SpoilerBlock().child_blocks["content"].features == SPOILER_FEATURES
    assert PARAGRAPH_FEATURES == ARTICLE_FEATURES


def test_round_trip_keeps_new_formatting():
    converter = ContentstateConverter(features=ARTICLE_FEATURES)
    contentstate = json.loads(converter.from_database_format(SAMPLE_HTML))
    types = [block["type"] for block in contentstate["blocks"]]
    assert types == ["header-four", "unstyled", "blockquote", "callout"]
    styles = {r["style"] for r in contentstate["blocks"][1]["inlineStyleRanges"]}
    assert styles == {"MARK", "STRIKETHROUGH", "CODE", "SUBSCRIPT", "SUPERSCRIPT"}

    html = re.sub(r' data-block-key="[^"]*"', "", converter.to_database_format(json.dumps(contentstate)))
    for fragment in (
        "<h4>Small heading</h4>",
        "<mark>highlighted</mark>",
        "<s>gone</s>",
        "<code>x = 1</code>",
        "<sub>2</sub>",
        "<sup>2</sup>",
        "<blockquote>A quoted line</blockquote>",
        '<div class="callout">Remember this</div>',
    ):
        assert fragment in html


def test_spoiler_drops_what_it_does_not_allow():
    converter = ContentstateConverter(features=SPOILER_FEATURES)
    html = converter.to_database_format(converter.from_database_format(SAMPLE_HTML))
    assert "<mark>highlighted</mark>" in html
    assert "callout" not in html
    assert "<code>" not in html


def test_editor_loads_word_count_script_and_styles():
    media = ArticleStreamBlock().child_blocks["paragraph"].field.widget.media
    rendered = str(media)
    assert "js/draftail-wordcount.js" in rendered
    assert "css/admin-draftail.css" in rendered


def test_post_editor_page_includes_the_features(admin_client, vi):
    category = CategoryPage.objects.get(slug="kinh-te", locale=vi)
    html = admin_client.get(
        reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))
    ).content.decode()
    assert "draftail-wordcount.js" in html
    assert "admin-draftail.css" in html
    assert "MARK" in html and "callout" in html


def test_paragraph_renders_new_markup_on_the_site():
    block = ArticleStreamBlock().child_blocks["paragraph"]
    html = block.render(block.to_python(SAMPLE_HTML))
    assert '<div class="rich-text">' in html
    assert "<mark>highlighted</mark>" in html
    assert '<div class="callout">Remember this</div>' in html
