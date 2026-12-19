import copy
import re
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from wagtail import blocks
from wagtail.contrib.table_block.blocks import TableBlock
from wagtail.embeds.blocks import EmbedBlock
from wagtail.images.blocks import ImageChooserBlock

from .rich_text import ARTICLE_FEATURES, SPOILER_FEATURES

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtube-nocookie.com",
    "youtube-nocookie.com",
}
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def youtube_video_id(url):
    """Return the 11-char video id for a YouTube URL, or None."""
    if not url:
        return None
    parsed = urlparse(str(url).strip())
    if parsed.scheme not in ("http", "https") or (parsed.hostname or "").lower() not in YOUTUBE_HOSTS:
        return None
    host = parsed.hostname.lower()
    candidate = None
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
    elif parsed.path == "/watch":
        candidate = parse_qs(parsed.query).get("v", [None])[0]
    else:
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v"):
            candidate = parts[1]
    if candidate and _YT_ID.match(candidate):
        return candidate
    return None


class YouTubeBlock(EmbedBlock):
    """EmbedBlock restricted to YouTube URLs, rendered as a lightweight facade."""

    def clean(self, value):
        # Validate the host first, so non-YouTube URLs are rejected without an oEmbed request.
        url = getattr(value, "url", value)
        if url and not youtube_video_id(url):
            raise ValidationError(_("Chỉ chấp nhận URL video YouTube."))
        return super().clean(value)

    def get_context(self, value, parent_context=None):
        context = super().get_context(value, parent_context)
        context["video_id"] = youtube_video_id(getattr(value, "url", value))
        return context

    class Meta:
        icon = "media"
        label = "YouTube"
        template = "partials/blocks/youtube.html"


class HeadingBlock(blocks.StructBlock):
    text = blocks.CharBlock(label=_("Tiêu đề"))
    level = blocks.ChoiceBlock(choices=[("h2", "H2"), ("h3", "H3"), ("h4", "H4")], default="h2")

    class Meta:
        icon = "title"
        template = "partials/blocks/heading.html"


class QuoteBlock(blocks.StructBlock):
    quote = blocks.TextBlock(label=_("Trích dẫn"))
    attribution = blocks.CharBlock(required=False, label=_("Nguồn"))

    class Meta:
        icon = "openquote"
        template = "partials/blocks/quote.html"


class CaptionedImageBlock(blocks.StructBlock):
    image = ImageChooserBlock()
    caption = blocks.CharBlock(required=False, label=_("Chú thích"))
    display = blocks.ChoiceBlock(
        choices=[("full", _("Toàn chiều rộng")), ("center", _("Căn giữa"))],
        default="center",
    )

    class Meta:
        icon = "image"
        template = "partials/blocks/image.html"


class GalleryImageBlock(blocks.StructBlock):
    image = ImageChooserBlock()
    caption = blocks.CharBlock(required=False, label=_("Chú thích"))


class GalleryBlock(blocks.StructBlock):
    title = blocks.CharBlock(required=False, label=_("Tiêu đề"))
    images = blocks.ListBlock(GalleryImageBlock(), min_num=1)

    class Meta:
        icon = "image"
        template = "partials/blocks/gallery.html"


class SpoilerBlock(blocks.StructBlock):
    summary = blocks.CharBlock(default="Spoiler", label=_("Nhãn"))
    content = blocks.RichTextBlock(features=SPOILER_FEATURES)

    class Meta:
        icon = "warning"
        template = "partials/blocks/spoiler.html"


class ChecklistItemBlock(blocks.StructBlock):
    text = blocks.CharBlock(label=_("Việc cần làm"))
    checked = blocks.BooleanBlock(required=False, label=_("Đã xong"))


class ChecklistBlock(blocks.StructBlock):
    title = blocks.CharBlock(required=False, label=_("Tiêu đề"))
    items = blocks.ListBlock(ChecklistItemBlock(), min_num=1, label=_("Mục"))

    class Meta:
        icon = "tasks"
        label = _("Danh sách kiểm")
        template = "partials/blocks/checklist.html"


TABLE_OPTIONS = {
    "startRows": 3,
    "startCols": 3,
    "contextMenu": [
        "row_above", "row_below", "---------",
        "col_left", "col_right", "---------",
        "remove_row", "remove_col", "---------",
        "undo", "redo",
    ],
    "height": 160,
}


class ArticleTableBlock(TableBlock):
    """Wagtail's spreadsheet-style table, with plain-text cells that wagtail-localize can translate.

    wagtail-localize does not know TableBlock: without these two hooks it raises
    "Unrecognised StreamField block type" when syncing a translation.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("table_options", TABLE_OPTIONS)
        super().__init__(**kwargs)

    def render(self, value, context=None):
        return super().render(trim_table(value), context=context)

    def get_translatable_segments(self, value):
        from wagtail_localize.segments import StringSegmentValue

        if not value:
            return []
        segments = []
        if (value.get("table_caption") or "").strip():
            segments.append(StringSegmentValue("caption", value["table_caption"]))
        for r, row in enumerate(value.get("data") or []):
            for c, cell in enumerate(row):
                if isinstance(cell, str) and cell.strip():
                    segments.append(StringSegmentValue(f"cell-{r}-{c}", cell))
        return segments

    def restore_translated_segments(self, value, segments):
        value = copy.deepcopy(value)
        for segment in segments:
            text = segment.render_text()
            if segment.path == "caption":
                value["table_caption"] = text
            elif match := re.fullmatch(r"cell-(\d+)-(\d+)", segment.path):
                r, c = int(match.group(1)), int(match.group(2))
                try:
                    value["data"][r][c] = text
                except (IndexError, KeyError, TypeError):
                    continue
        return value

    class Meta:
        icon = "table"
        label = _("Bảng")
        template = "partials/blocks/table.html"


def _blank(cell):
    return cell is None or not str(cell).strip()


def trim_table(value):
    """Drop trailing empty rows and columns (the editor starts with a spare 3x3 grid).

    Only trailing ones go, so the row/column indexes used by merged cells and cell classes
    stay valid.
    """
    if not value or not value.get("data"):
        return value
    data = [list(row) for row in value["data"]]
    while len(data) > 1 and all(_blank(cell) for cell in data[-1]):
        data.pop()
    width = max(len(row) for row in data)
    while width > 1 and all(_blank(row[width - 1]) for row in data if len(row) >= width):
        width -= 1
    return {**value, "data": [row[:width] for row in data]}


def table_value(rows, header=True, caption=""):
    """A TableBlock value from a list of rows of strings (used by the importer)."""
    width = max((len(row) for row in rows), default=0)
    data = [list(row) + [""] * (width - len(row)) for row in rows]
    choice = "row" if header else "neither"
    return {
        "data": data,
        "table_caption": caption,
        "table_header_choice": choice,
        "first_row_is_table_header": header,
        "first_col_is_header": False,
    }


class ArticleStreamBlock(blocks.StreamBlock):
    paragraph = blocks.RichTextBlock(
        features=ARTICLE_FEATURES,
        template="partials/blocks/paragraph.html",
    )
    heading = HeadingBlock()
    quote = QuoteBlock()
    image = CaptionedImageBlock()
    gallery = GalleryBlock()
    youtube = YouTubeBlock()
    spoiler = SpoilerBlock()
    checklist = ChecklistBlock()
    table = ArticleTableBlock()
