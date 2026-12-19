"""Custom Draftail features and the feature lists the article editors use.

See https://docs.wagtail.org/en/stable/extending/extending_draftail.html
- ``mark``: inline highlight, stored as ``<mark>``.
- ``callout``: a boxed note block, stored as ``<div class="callout">``.
- ``wordcount``: a word count and reading time in the editor's bottom toolbar (no stored markup).
"""

from django.utils.translation import gettext_lazy as _

EDITOR_CSS = {"all": ["css/admin-draftail.css"]}
# Highlighter pen over a bar, as SVG paths on Draftail's 1024x1024 grid.
HIGHLIGHTER_ICON = [
    "M672 96l224 224-384 384H288V480z",
    "M128 832h768v128H128z",
]

# Main text of review episodes and posts (ArticleStreamBlock.paragraph).
ARTICLE_FEATURES = [
    "h2", "h3", "h4",
    "bold", "italic", "mark", "strikethrough", "superscript", "subscript", "code",
    "link", "ol", "ul", "blockquote", "callout", "hr",
    "wordcount",
]
# Hidden text inside a spoiler block.
SPOILER_FEATURES = ["bold", "italic", "mark", "strikethrough", "link", "ol", "ul"]


def register_features(features):
    # Imported here: core/blocks.py imports this module while models are still loading.
    from wagtail.admin.rich_text.converters.html_to_contentstate import (
        BlockElementHandler,
        InlineStyleElementHandler,
    )
    from wagtail.admin.rich_text.editors.draftail import features as draftail_features

    features.register_editor_plugin(
        "draftail",
        "mark",
        draftail_features.InlineStyleFeature(
            {"type": "MARK", "icon": HIGHLIGHTER_ICON, "description": _("Tô sáng")},
            css=EDITOR_CSS,
        ),
    )
    features.register_converter_rule(
        "contentstate",
        "mark",
        {
            "from_database_format": {"mark": InlineStyleElementHandler("MARK")},
            "to_database_format": {"style_map": {"MARK": "mark"}},
        },
    )

    features.register_editor_plugin(
        "draftail",
        "callout",
        draftail_features.BlockFeature(
            {
                "type": "callout",
                "icon": "info-circle",
                "description": _("Khung ghi chú"),
                "element": "div",
            },
            css=EDITOR_CSS,
        ),
    )
    features.register_converter_rule(
        "contentstate",
        "callout",
        {
            "from_database_format": {"div[class=callout]": BlockElementHandler("callout")},
            "to_database_format": {
                "block_map": {"callout": {"element": "div", "props": {"class": "callout"}}}
            },
        },
    )

    features.register_editor_plugin(
        "draftail",
        "wordcount",
        draftail_features.ControlFeature(
            {"type": "wordcount"},
            js=["js/draftail-wordcount.js"],
            css=EDITOR_CSS,
        ),
    )
