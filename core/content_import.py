"""Import an article body from Google Docs, Word (.docx) or Markdown (.md).

wagtail-content-import parses a document into intermediate elements
({"type": "heading" | "html" | "image" | "table", "value": ...}); ArticleMapper turns them
into ArticleStreamBlock blocks, so all three formats follow the same writing rules
(docs/content-import.md):

- the first Heading 1 (Markdown "# ...") becomes the page title;
- other Heading 1/2 -> H2 section, Heading 3 -> H3, Heading 4-6 -> H4;
- a paragraph starting with ">" (or a Markdown blockquote) -> quote; a "— source" line as its
  last line or as the next paragraph is the attribution;
- a paragraph that is only a YouTube link -> YouTube block;
- "[spoiler]" ... "[/spoiler]" (or "[spoiler: label]") on their own lines -> spoiler box;
- images in a Google Doc -> image blocks (Word and Markdown images are skipped);
- tables (Word, Google Docs, Markdown "| a | b |") -> table block, first row as header;
- a list whose items all start with "[ ]" or "[x]" (Markdown task list) -> checklist block;
- everything else (bold, italic, links, lists) stays as rich text.
"""

import logging
import re
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup, NavigableString
from django.template.loader import render_to_string
from django.utils.html import escape
from django.utils.safestring import mark_safe
from wagtail_content_import.models import ContentImportMixin
from wagtail_content_import.parsers import get_docx_parser
from wagtail_content_import.pickers import Picker

from .blocks import table_value, youtube_video_id
from .rich_text import ARTICLE_FEATURES, SPOILER_FEATURES
from .slugs import vi_slugify

logger = logging.getLogger(__name__)

# Same lists as ArticleStreamBlock in core/blocks.py.
PARAGRAPH_FEATURES = ARTICLE_FEATURES
HEADING_LEVELS = {"h1": "h2", "h2": "h2", "h3": "h3", "h4": "h4", "h5": "h4", "h6": "h4"}
SPOILER_OPEN = re.compile(r"^\[spoiler(?:\s*:\s*(?P<label>[^\]]*))?\]$", re.IGNORECASE)
SPOILER_CLOSE = re.compile(r"^\[/spoiler\]$", re.IGNORECASE)
TASK_ITEM = re.compile(r"^\[(?P<mark>[ xX])\]\s+(?P<text>.+)$")
ATTRIBUTION = re.compile(r"^(?:—|–|--?)\s*")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
# The Google Docs JSON is posted by the editor's browser, so its image URLs can be anything.
# The server only fetches images from Google's own image host (no server-side request to
# internal addresses or cloud metadata endpoints).
IMAGE_HOST_SUFFIX = ".googleusercontent.com"
# Never imported, not even as text.
DROPPED_TAGS = {"script", "style", "iframe", "object", "embed", "noscript", "template"}


class ArticleMapper:
    """Map intermediate elements to ArticleStreamBlock (block name, value) pairs."""

    def __init__(self):
        # Imported here: the converters need the app registry, and this module is imported
        # by page models while it is still loading.
        from wagtail_content_import.mappers.converters import ImageConverter, RichTextConverter

        self.paragraph = RichTextConverter("paragraph", features=PARAGRAPH_FEATURES)
        self.spoiler_text = RichTextConverter("spoiler", features=SPOILER_FEATURES)
        self.image = ImageConverter("image")

    def map(self, elements, user=None, **kwargs):
        self.blocks, self.buffer, self.spoiler = [], [], None
        for element in elements:
            kind = element.get("type")
            if kind == "heading":
                self._heading("h2", element["value"])
            elif kind == "html":
                for node in _top_level_nodes(element["value"]):
                    self._node(node)
            elif kind == "image":
                self._image(element, user)
            elif kind == "table":
                rows = [[cell.get_text().strip() for cell in row] for row in element["value"].rows]
                self._table(rows, header=True)
        if self.spoiler is not None:
            self._close_spoiler()
        self._flush()
        return self.blocks

    # --- one top-level HTML node --------------------------------------------------------
    def _node(self, node):
        name = node.name
        text = node.get_text(" ", strip=True)
        if name in HEADING_LEVELS:
            if self.spoiler is not None:  # no heading blocks inside a spoiler box
                self._html(f"<p><b>{escape(text)}</b></p>")
            else:
                self._heading(HEADING_LEVELS[name], text)
        elif name == "blockquote":
            self._quote(node.get_text("\n", strip=True))
        elif name == "table":
            rows = [
                [cell.get_text(" ", strip=True) for cell in tr.find_all(["th", "td"])]
                for tr in node.find_all("tr")
            ]
            first = node.find("tr")
            self._table(rows, header=bool(first and first.find("th")))
        elif name == "ul" and self.spoiler is None and (items := _task_items(node)):
            self._flush()
            self.blocks.append(("checklist", {"title": "", "items": items}))
        elif name == "p" and (match := SPOILER_OPEN.match(text)):
            self._open_spoiler(match.group("label"))
        elif name == "p" and SPOILER_CLOSE.match(text):
            if self.spoiler is not None:
                self._close_spoiler()
        elif name == "p" and self.spoiler is None and youtube_video_id(text):
            self._flush()
            self.blocks.append(("youtube", text))
        elif name == "p" and text[:1] in "—–" and text and self._last_quote_without_source():
            # Word/Google Docs: the "— source" line is usually its own paragraph after the quote.
            self.blocks[-1][1]["attribution"] = ATTRIBUTION.sub("", text)[:255]
        elif name == "p" and text.startswith(">"):
            self._quote(node.get_text("\n", strip=True).lstrip(">").strip())
        elif name == "p" and not text:
            return  # empty paragraph
        elif name == "img" or name in DROPPED_TAGS:
            return  # images in Markdown/HTML are not fetched; add them in the editor
        else:
            self._html(str(node))

    def _last_quote_without_source(self):
        return (self.spoiler is None and not self.buffer and self.blocks
                and self.blocks[-1][0] == "quote" and not self.blocks[-1][1]["attribution"])

    # --- block builders -------------------------------------------------------------------
    def _html(self, html):
        (self.spoiler["parts"] if self.spoiler is not None else self.buffer).append(html)

    def _flush(self):
        if self.buffer:
            block = self.paragraph({"value": "".join(self.buffer)})
            if block[1].source.strip():
                self.blocks.append(block)
            self.buffer = []

    def _heading(self, level, text):
        text = (text or "").strip()
        if text:
            self._flush()
            self.blocks.append(("heading", {"text": text[:255], "level": level}))

    def _quote(self, text):
        lines = [line.strip().lstrip(">").strip() for line in text.splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            return
        attribution = ""
        if len(lines) > 1 and ATTRIBUTION.match(lines[-1]):
            attribution = ATTRIBUTION.sub("", lines.pop())
        if self.spoiler is not None:
            self._html(f"<p><i>{escape(' '.join(lines))}</i></p>")
            return
        self._flush()
        self.blocks.append(("quote", {"quote": "\n".join(lines), "attribution": attribution[:255]}))

    def _open_spoiler(self, label):
        if self.spoiler is not None:
            self._close_spoiler()
        self._flush()
        self.spoiler = {"label": (label or "").strip() or "Spoiler", "parts": []}

    def _close_spoiler(self):
        spoiler, self.spoiler = self.spoiler, None
        content = self.spoiler_text({"value": "".join(spoiler["parts"])})[1]
        if content.source.strip():
            self.blocks.append(("spoiler", {"summary": spoiler["label"][:255], "content": content}))

    def _table(self, rows, header):
        rows = [row for row in rows if any(cell for cell in row)]
        if not rows:
            return
        if self.spoiler is not None:  # spoilers hold rich text only: keep the rows as lines
            self._html("".join(f"<p>{escape(' | '.join(row))}</p>" for row in rows))
            return
        self._flush()
        self.blocks.append(("table", table_value(rows, header=header)))

    def _image(self, element, user):
        if not is_allowed_image_url(element.get("value")):
            logger.warning("Content import: image URL not from Google, skipped: %.200s", element.get("value"))
            return
        try:
            _name, image = self.image(element, user=user)
        except Exception:  # unreachable or non-image URL: skip it, keep importing
            logger.warning("Content import: could not fetch image %s", element.get("value"), exc_info=True)
            return
        if image is not None:
            self._flush()
            self.blocks.append(("image", {"image": image, "caption": "", "display": "center"}))


def is_allowed_image_url(url):
    try:
        parsed = urlparse(str(url or ""))
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and host.endswith(IMAGE_HOST_SUFFIX) and parsed.port in (None, 443)


def _task_items(ul):
    """Items of a "[ ] text" / "[x] text" list (Markdown task list), or None for a normal list."""
    items = []
    for li in ul.find_all("li", recursive=False):
        match = TASK_ITEM.match(li.get_text(" ", strip=True))
        if not match:
            return None
        items.append({"text": match.group("text")[:255], "checked": match.group("mark") != " "})
    return items or None


def _top_level_nodes(html):
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup.find_all(DROPPED_TAGS):
        tag.decompose()
    for child in soup.contents:
        if isinstance(child, NavigableString):
            if child.strip():
                wrapper = soup.new_tag("p")
                wrapper.string = str(child).strip()
                yield wrapper
        elif child.name:
            yield child


class ArticleImportMixin(ContentImportMixin):
    """Page mixin: 'Import from …' buttons fill the title and the `body` StreamField."""

    mapper_class = ArticleMapper

    def update_from_import(self, parsed_doc, user):
        elements = list(parsed_doc.get("elements") or [])
        title = (parsed_doc.get("title") or "").strip()
        if elements and elements[0].get("type") == "heading":
            title = (elements.pop(0).get("value") or "").strip() or title
        if title:
            self.title = title[:255]
        if not self.pk:  # never change the URL of an existing page
            self.slug = vi_slugify(self.title)
        stream_block = self.body.stream_block
        self.body = [
            (name, stream_block.child_blocks[name].normalize(value))
            for name, value in self.mapper_class().map(elements, user=user)
        ]


# --- File upload pickers (Word, Markdown) -------------------------------------------------
class UploadPicker(Picker):
    """An 'Import from …' button that uploads a file from the editor's computer."""

    js_template = "admin/content_import_upload_picker.html"
    accept = ""
    field_name = ""

    def render_js_init(self, request):
        return mark_safe(  # noqa: S308 - our own template
            render_to_string(self.js_template, {"picker": self}, request=request)
        )

    def read(self, upload):
        if upload.size > MAX_UPLOAD_BYTES:
            raise ValueError("file too large")
        return self.parse(upload)

    class Media:
        js = []


class WordPicker(UploadPicker):
    name = "word"
    verbose_name = "Word (.docx)"
    icon = "icon-doc-full"
    accept = ".docx"
    field_name = "word-doc"

    def parse(self, upload):
        return _ordered_docx_parser()(upload.file).parse()


def _ordered_docx_parser():
    """The stock DocxParser reads paragraphs only and silently drops tables; this one keeps
    paragraphs and tables in document order (python-docx iter_inner_content)."""
    from docx.table import Table as DocxTable
    from wagtail_content_import.parsers.tables import Cell, Table

    base = get_docx_parser()

    class OrderedDocxParser(base):
        def parse(self):
            title = self.document.core_properties.title
            elements = []
            for item in self.document.iter_inner_content():
                if isinstance(item, DocxTable):
                    rows = [[Cell(cell.text) for cell in row.cells] for row in item.rows]
                    elements.append({"type": "table", "value": Table(rows)})
                    continue
                style = item.style.name if item.style is not None else ""
                if style == "Heading 1":
                    element = {"type": "heading", "value": item.text}
                    title = title or item.text
                elif style[:-1] == "Heading ":
                    element = self.paragraph_to_html(item, outer_tag="h" + style[-1])
                else:
                    element = self.paragraph_to_html(item)
                if element["value"]:
                    elements.append(element)
            return {"title": title, "elements": elements}

    return OrderedDocxParser


class MarkdownPicker(UploadPicker):
    name = "markdown"
    verbose_name = "Markdown (.md)"
    icon = "icon-doc-empty"
    accept = ".md,.markdown,.txt"
    field_name = "markdown-doc"

    def parse(self, upload):
        text = upload.read().decode("utf-8-sig")
        return parse_markdown(text, fallback_title=Path(upload.name or "").stem)


UPLOAD_PICKERS = [WordPicker(), MarkdownPicker()]

# Spoiler markers must be paragraphs of their own even without blank lines around them.
_MARKER_LINE = re.compile(r"^[ \t]*(\[/?spoiler[^\]\n]*\])[ \t]*$", re.IGNORECASE | re.MULTILINE)


def parse_markdown(text, fallback_title=""):
    import markdown

    text = _MARKER_LINE.sub(r"\n\1\n", text)
    html = markdown.markdown(text, extensions=["sane_lists", "tables"], output_format="html")
    soup = BeautifulSoup(html, "html.parser")
    elements = []
    first = soup.find(True)
    if first is not None and first.name == "h1":
        elements.append({"type": "heading", "value": first.get_text(" ", strip=True)})
        first.decompose()
    # Raw HTML inside Markdown is cleaned to the allowed rich-text features by the mapper.
    elements.append({"type": "html", "value": str(soup)})
    return {"title": fallback_title, "elements": elements}
