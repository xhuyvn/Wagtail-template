import re
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from wagtail import blocks
from wagtail.embeds.blocks import EmbedBlock
from wagtail.images.blocks import ImageChooserBlock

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
    content = blocks.RichTextBlock(features=["bold", "italic", "link", "ol", "ul"])

    class Meta:
        icon = "warning"
        template = "partials/blocks/spoiler.html"


class ArticleStreamBlock(blocks.StreamBlock):
    paragraph = blocks.RichTextBlock(
        features=["h2", "h3", "bold", "italic", "link", "ol", "ul", "hr"],
        template="partials/blocks/paragraph.html",
    )
    heading = HeadingBlock()
    quote = QuoteBlock()
    image = CaptionedImageBlock()
    gallery = GalleryBlock()
    youtube = YouTubeBlock()
    spoiler = SpoilerBlock()
