"""Writing templates: start a new review episode or news post from a ready-made structure.

Flow (Wagtail has no hook that changes a new page before its form is built):
1. The "add page" URL carries ``?mau=<id>``. The ``before_create_page`` hook (core/wagtail_hooks.py)
   calls ``remember()``, which looks the template up for that page type.
2. Wagtail then sends ``init_new_page`` with the new, unsaved page; ``apply_template()`` copies the
   template's body into it, so the form opens pre-filled. Nothing is saved until the editor saves.
3. ``WritingTemplatePanel`` on the add form lists the templates that fit the page type.

A page type opts in with ``writing_template_kind = "review"`` / ``"post"`` and a ``body`` field;
``writing_template_image_field`` names its featured-image field. A template also carries an image
(copied into that field) and a page description (copied into ``search_description``).
"""

from contextvars import ContextVar
from urllib.parse import urlencode

from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import Panel

from .blocks import table_value

QUERY_PARAM = "mau"
_chosen = ContextVar("writing_template", default=None)


def template_kind(page_class):
    return getattr(page_class, "writing_template_kind", None)


def image_field(page_class):
    return getattr(page_class, "writing_template_image_field", None)


def templates_for(page_class):
    from .models import WritingTemplate

    kind = template_kind(page_class)
    if kind is None:
        return WritingTemplate.objects.none()
    return WritingTemplate.for_kind(kind)


def remember(request, page_class):
    """Called by before_create_page: note which template the new page should start from."""
    template = None
    raw = request.GET.get(QUERY_PARAM, "") if request.method == "GET" else ""
    if raw.isdigit():
        template = templates_for(page_class).filter(pk=int(raw)).first()
    _chosen.set(template)


def apply_template(sender, page, parent=None, **kwargs):
    """init_new_page receiver: copy the remembered template's body into the new page."""
    template = _chosen.get()
    _chosen.set(None)
    if template is None or template_kind(type(page)) is None:
        return
    page.body = [(child.block_type, child.value) for child in template.body]
    field = image_field(type(page))
    if field and template.image_id:
        setattr(page, f"{field}_id", template.image_id)
    if template.page_description:
        page.search_description = template.page_description


class WritingTemplatePanel(Panel):
    """Links to restart the add form from each template that fits this page type."""

    def __init__(self, **kwargs):
        kwargs.setdefault("heading", _("Mẫu bài viết"))
        super().__init__(**kwargs)

    class BoundPanel(Panel.BoundPanel):
        template_name = "admin/writing_template_panel.html"

        class Media:
            css = {"all": ["css/admin-writing-templates.css"]}

        @cached_property
        def templates(self):
            return list(templates_for(self.panel.model).select_related("image"))

        def is_shown(self):
            return (
                self.instance.pk is None
                and self.request is not None
                and bool(self.templates)
                and super().is_shown()
            )

        def get_context_data(self, parent_context=None):
            context = super().get_context_data(parent_context)
            params = {k: v for k, v in self.request.GET.items() if k != QUERY_PARAM}
            current = self.request.GET.get(QUERY_PARAM, "")
            context["choices"] = [
                {
                    "template": template,
                    "url": f"{self.request.path}?{urlencode({**params, QUERY_PARAM: template.pk})}",
                    "active": current == str(template.pk),
                }
                for template in self.templates
            ]
            context["blank_url"] = self.request.path + (f"?{urlencode(params)}" if params else "")
            context["using_template"] = any(choice["active"] for choice in context["choices"])
            return context


# --- starter templates (created by `manage.py setup_sites`) -------------------------------
def _p(text):
    return ("paragraph", f"<p>{text}</p>")


def _h(text, level="h2"):
    return ("heading", {"text": text, "level": level})


STARTER_TEMPLATES = [
    {
        "name": "Review một kỳ",
        "kind": "review",
        "description": "Tóm tắt, điểm nhấn, chấm điểm và phần spoiler cho một kỳ review.",
        "page_description": "[1–2 câu: kỳ này đọc chương nào, điều đáng chú ý nhất, có spoiler hay không.]",
        "body": [
            _p("[Mở đầu 2–3 câu: kỳ này nói về chương nào, cảm nhận chung.]"),
            _h("Tóm tắt"),
            _p("[Tóm tắt diễn biến chính, không tiết lộ kết.]"),
            _h("Điểm nhấn"),
            ("checklist", {"title": "", "items": [
                {"text": "[Điểm nhấn 1]", "checked": True},
                {"text": "[Điểm nhấn 2]", "checked": True},
                {"text": "[Điều còn hụt hẫng]", "checked": False},
            ]}),
            _h("Chấm điểm"),
            ("table", table_value([
                ["Tiêu chí", "Điểm", "Ghi chú"],
                ["Cốt truyện", "[ /10]", ""],
                ["Nhân vật", "[ /10]", ""],
                ["Văn phong", "[ /10]", ""],
            ])),
            ("spoiler", {"summary": "Kết kỳ này", "content": "<p>[Phần tiết lộ, nếu có.]</p>"}),
            _h("Kết luận"),
            _p("[Có nên đọc tiếp không? Dành cho ai?]"),
        ],
    },
    {
        "name": "Tin nhanh",
        "kind": "post",
        "description": "Sapo, diễn biến, trích dẫn và bảng số liệu cho một tin ngắn.",
        "page_description": "[Một câu tóm tắt tin: ai, làm gì, khi nào, ở đâu.]",
        "body": [
            ("paragraph", "<p><b>[Sapo: ai, làm gì, khi nào, ở đâu — một câu.]</b></p>"),
            _h("Diễn biến"),
            _p("[Chi tiết sự việc theo thứ tự thời gian.]"),
            ("quote", {"quote": "[Câu trích dẫn của người trong cuộc.]", "attribution": "[Tên, chức danh]"}),
            _h("Số liệu"),
            ("table", table_value([
                ["Chỉ số", "Trước", "Sau"],
                ["[Tên chỉ số]", "", ""],
            ])),
            _p("[Bối cảnh hoặc bước tiếp theo.]"),
        ],
    },
    {
        "name": "Bài phân tích",
        "kind": "all",
        "description": "Bối cảnh, phân tích, kết luận — dùng được cho cả review và tin tức.",
        "page_description": "[1–2 câu: bài phân tích điều gì và kết luận chính.]",
        "body": [
            ("paragraph", '<div class="callout">[Tóm tắt nhanh: 3 ý chính của bài.]</div>'),
            _h("Bối cảnh"),
            _p("[Vì sao chủ đề này đáng chú ý lúc này.]"),
            _h("Phân tích"),
            _h("[Luận điểm 1]", "h3"),
            _p("[Lập luận và dẫn chứng.]"),
            _h("[Luận điểm 2]", "h3"),
            _p("[Lập luận và dẫn chứng.]"),
            _h("Kết luận"),
            _p("[Ý chính người đọc nên nhớ.]"),
        ],
    },
]


def ensure_starter_templates():
    """Create the starter templates that are missing (by name); never overwrite edits.

    An existing starter template with no page description gets the starter one (added later).
    """
    from .models import WritingTemplate

    created = 0
    for spec in STARTER_TEMPLATES:
        template, was_created = WritingTemplate.objects.get_or_create(
            name=spec["name"],
            defaults={key: spec[key] for key in ("kind", "description", "page_description", "body")},
        )
        created += was_created
        if not was_created and not template.page_description:
            template.page_description = spec["page_description"]
            template.save(update_fields=["page_description"])
    return created


# --- "Lưu làm mẫu": save an existing page's body as a new template --------------------------
def can_save_as_template(page, user):
    """Article pages only; the user needs to add templates and to edit the page."""
    page_class = page.specific_class
    return (
        template_kind(page_class) is not None
        and user.has_perm("core.add_writingtemplate")
        and page.permissions_for_user(user).can_edit()
    )


def save_as_template_url(page):
    from django.urls import reverse

    return reverse("writing_template_from_page", args=(page.pk,))


def unique_template_name(base):
    from .models import WritingTemplate

    base = base[:90].strip() or "Mẫu"
    name, n = base, 2
    while WritingTemplate.objects.filter(name=name).exists():
        name, n = f"{base} ({n})", n + 1
    return name


def make_template_from_page(page, name, kind, description=""):
    """Copy the page's latest content (the draft if there is one) into a new WritingTemplate:
    body, featured image and search description."""
    from .models import WritingTemplate

    content = page.specific.get_latest_revision_as_object() if page.latest_revision_id else page.specific
    field = image_field(type(content))
    return WritingTemplate.objects.create(
        name=name,
        kind=kind,
        description=description,
        image_id=getattr(content, f"{field}_id", None) if field else None,
        page_description=content.search_description,
        body=[(child.block_type, child.value) for child in content.body],
    )
