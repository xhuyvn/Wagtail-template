from django.core.validators import RegexValidator
from django.db import models
from django.template.loader import select_template
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import StreamField
from wagtail.models import Site, TranslatableMixin
from wagtail.search import index
from wagtail.snippets.models import register_snippet
from wagtail_localize.fields import SynchronizedField, TranslatableField

from .blocks import ArticleStreamBlock

hex_color_validator = RegexValidator(
    r"^#[0-9A-Fa-f]{6}$",
    _("Nhập mã màu Hex dạng #RRGGBB."),
)

TEMPLATE_SET_CHOICES = [
    ("site_a", _("Site A — Blog review truyện")),
    ("site_b", _("Site B — Báo điện tử")),
]


@register_setting(icon="view")
class ThemeSettings(BaseSiteSetting):
    template_set = models.CharField(
        max_length=20, choices=TEMPLATE_SET_CHOICES, blank=True,
        help_text=_("Bộ template dùng cho site này. Để trống: dùng templates/default/."),
    )
    primary_color = models.CharField(max_length=7, default="#1d4ed8", validators=[hex_color_validator])
    secondary_color = models.CharField(max_length=7, default="#0f172a", validators=[hex_color_validator])
    background_color = models.CharField(max_length=7, default="#ffffff", validators=[hex_color_validator])
    logo = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    background_image = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    panels = [
        FieldPanel("template_set"),
        MultiFieldPanel(
            [FieldPanel("primary_color"), FieldPanel("secondary_color"), FieldPanel("background_color")],
            heading=_("Màu sắc"),
        ),
        FieldPanel("logo"),
        FieldPanel("background_image"),
    ]

    class Meta:
        verbose_name = _("Giao diện")


def get_template_set(request):
    """Template set ("site_a" / "site_b" / "default") for the site serving `request`."""
    if request is None:
        return "default"
    cached = getattr(request, "_template_set", None)
    if cached:
        return cached
    site = Site.find_for_request(request)
    value = "default"
    if site is not None:
        value = ThemeSettings.for_site(site).template_set or "default"
    request._template_set = value
    return value


class SiteTemplateMixin:
    """Resolve page templates per site: <set>/<app>/<model>.html, falling back to default/."""

    def get_template_candidates(self, request):
        meta = self._meta
        name = f"{meta.app_label}/{_snake(meta.object_name)}.html"
        template_set = get_template_set(request)
        candidates = []
        if template_set != "default":
            candidates.append(f"{template_set}/{name}")
        candidates += [f"default/{name}", "default/page.html"]
        return candidates

    def get_template(self, request, *args, **kwargs):
        return select_template(self.get_template_candidates(request)).template.name

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["template_set"] = get_template_set(request)
        context["base_template"] = f"{context['template_set']}/base.html"
        return context


def _snake(name):
    out = []
    for i, ch in enumerate(name):
        if ch.isupper() and i:
            out.append("_")
        out.append(ch.lower())
    return "".join(out)


class SeoMixin(models.Model):
    """Uses Wagtail's seo_title / search_description; adds og_image + JSON-LD."""

    og_image = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        verbose_name=_("Ảnh Open Graph"),
    )

    seo_panels = [FieldPanel("og_image")]
    og_type = "website"

    class Meta:
        abstract = True

    def get_og_image(self):
        return self.og_image

    def get_json_ld(self, request):
        return {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": self.seo_title or self.title,
            "url": self.get_full_url(request),
            "inLanguage": self.locale.language_code,
        }


@register_snippet
class Author(index.Indexed, models.Model):
    name = models.CharField(max_length=150, verbose_name=_("Tên"))
    bio = models.TextField(blank=True, verbose_name=_("Giới thiệu"))
    photo = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    panels = [FieldPanel("name"), FieldPanel("bio"), FieldPanel("photo")]
    search_fields = [index.SearchField("name"), index.AutocompleteField("name")]

    class Meta:
        verbose_name = _("Tác giả bài viết")
        verbose_name_plural = _("Tác giả bài viết")
        ordering = ["name"]

    def __str__(self):
        return self.name


@register_snippet
class Genre(TranslatableMixin, models.Model):
    """Novel genre. Translatable (vi/en) — tags are not translatable, so a snippet is used."""

    name = models.CharField(max_length=100, verbose_name=_("Tên thể loại"))
    slug = models.SlugField(max_length=100)

    panels = [FieldPanel("name"), FieldPanel("slug")]
    translatable_fields = [TranslatableField("name"), SynchronizedField("slug")]

    class Meta(TranslatableMixin.Meta):
        verbose_name = _("Thể loại")
        verbose_name_plural = _("Thể loại")
        ordering = ["name"]

    def __str__(self):
        return self.name


class WritingTemplate(models.Model):
    """A starting structure for a new article (review episode or news post).

    Chosen on the "add page" form (?mau=<id>); its body is copied into the new page, which the
    editor then fills in. Admin-only, so not translatable. See core/writing_templates.py.
    """

    KIND_ALL = "all"
    KIND_REVIEW = "review"
    KIND_POST = "post"
    KIND_CHOICES = [
        (KIND_ALL, _("Mọi loại bài")),
        (KIND_REVIEW, _("Kỳ review truyện")),
        (KIND_POST, _("Bài viết tin tức")),
    ]

    name = models.CharField(max_length=100, unique=True, verbose_name=_("Tên mẫu"))
    description = models.CharField(max_length=255, blank=True, verbose_name=_("Mô tả"))
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default=KIND_ALL,
                            verbose_name=_("Dùng cho"))
    image = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        verbose_name=_("Ảnh đại diện"),
        help_text=_("Điền sẵn ảnh đại diện của bài mới và hiện trong danh sách chọn mẫu."),
    )
    page_description = models.TextField(
        blank=True, verbose_name=_("Mô tả bài viết"),
        help_text=_("Điền sẵn ô “Search description” của bài mới: đoạn mô tả hiện ở thẻ bài và trong kết quả tìm kiếm."),
    )
    body = StreamField(ArticleStreamBlock(), blank=True, verbose_name=_("Nội dung mẫu"))

    panels = [
        FieldPanel("name"),
        FieldPanel("description"),
        FieldPanel("kind"),
        FieldPanel("image"),
        FieldPanel("page_description"),
        FieldPanel("body"),
    ]

    class Meta:
        verbose_name = _("Mẫu bài viết")
        verbose_name_plural = _("Mẫu bài viết")
        ordering = ["name"]

    def __str__(self):
        return self.name

    @classmethod
    def for_kind(cls, kind):
        return cls.objects.filter(kind__in=[cls.KIND_ALL, kind])
