from django.contrib.syndication.views import Feed
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.feedgenerator import Atom1Feed, Rss201rev2Feed
from django.utils.translation import gettext_lazy as _
from modelcluster.fields import ParentalKey
from wagtail.admin.forms import WagtailAdminPageForm
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.contrib.routable_page.models import RoutablePageMixin, path
from wagtail.fields import RichTextField, StreamField
from wagtail.models import Orderable, Page
from wagtail.search import index
from wagtail_localize.fields import SynchronizedField, TranslatableField

from core.blocks import ArticleStreamBlock
from core.models import Genre, SeoMixin, SiteTemplateMixin
from core.content_import import ArticleImportMixin
from core.slugs import AsciiSlugMixin
from core.writing_templates import WritingTemplatePanel

SCORE_VALIDATORS = [MinValueValidator(1), MaxValueValidator(10)]


# ---------------------------------------------------------------------------
# Feeds
# ---------------------------------------------------------------------------
class ReviewFeed(Feed):
    """RSS/Atom feed. Language defaults to the active language (/en/... -> "en")."""

    feed_type = Rss201rev2Feed

    def __init__(self, request, title, link, description, items, feed_type=None):
        super().__init__()
        self.request = request
        self._title, self._link, self._description, self._items = title, link, description, items
        if feed_type:
            self.feed_type = feed_type

    def __call__(self, request, *args, **kwargs):
        response = super().__call__(request, *args, **kwargs)
        response["Cache-Control"] = "public, max-age=0, s-maxage=300"
        return response

    def title(self):
        return self._title

    def link(self):
        return self._link

    def description(self):
        return self._description

    def items(self):
        return self._items

    def item_title(self, item):
        return item.display_title

    def item_description(self, item):
        return item.search_description or item.display_title

    def item_link(self, item):
        return item.get_full_url(self.request)

    def item_pubdate(self, item):
        return item.first_published_at or timezone.now()


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
class BlogHomePage(AsciiSlugMixin, SiteTemplateMixin, SeoMixin, RoutablePageMixin, Page):
    intro = RichTextField(blank=True)

    content_panels = Page.content_panels + [FieldPanel("intro")]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    parent_page_types = ["wagtailcore.Page"]
    subpage_types = ["novels.NovelIndexPage"]
    max_count_per_parent = 1

    class Meta:
        verbose_name = _("Trang chủ blog (Site A)")
        verbose_name_plural = _("Trang chủ blog (Site A)")

    def latest_reviews(self, limit=6):
        return (
            ReviewPage.objects.live().public().descendant_of(self)
            .select_related("cover_override").order_by("-first_published_at")[:limit]
        )

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["latest_reviews"] = self.latest_reviews(limit=7)  # one featured + six cards
        context["novel_index"] = NovelIndexPage.objects.live().child_of(self).first()
        context["novels"] = self.latest_novels()
        return context

    def latest_novels(self, limit=8):
        return (
            NovelPage.objects.live().public().descendant_of(self)
            .select_related("cover").order_by("-last_published_at")[:limit]
        )

    @path("feed/")
    def site_feed(self, request):
        items = ReviewPage.objects.live().public().descendant_of(self).order_by("-first_published_at")[:30]
        return ReviewFeed(request, self.title, self.get_full_url(request), self.search_description, items)(request)

    @path("feed/atom/")
    def site_feed_atom(self, request):
        items = ReviewPage.objects.live().public().descendant_of(self).order_by("-first_published_at")[:30]
        return ReviewFeed(request, self.title, self.get_full_url(request), self.search_description, items,
                          feed_type=Atom1Feed)(request)


class NovelIndexPage(AsciiSlugMixin, SiteTemplateMixin, SeoMixin, Page):
    intro = RichTextField(blank=True)

    content_panels = Page.content_panels + [FieldPanel("intro")]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    parent_page_types = ["novels.BlogHomePage"]
    subpage_types = ["novels.NovelPage"]

    class Meta:
        verbose_name = _("Danh sách truyện")
        verbose_name_plural = _("Danh sách truyện")

    def get_novels(self, request):
        novels = NovelPage.objects.live().public().child_of(self).select_related("cover")
        genre = request.GET.get("genre")
        status = request.GET.get("status")
        if genre:
            novels = novels.filter(novel_genres__genre__slug=genre)
        if status in dict(NovelPage.STATUS_CHOICES):
            novels = novels.filter(status=status)
        # Sort by latest published review; novels without reviews go last.
        latest = (
            ReviewPage.objects.live().filter(path__startswith=models.OuterRef("path"))
            .order_by("-first_published_at").values("first_published_at")[:1]
        )
        return novels.annotate(latest_review=models.Subquery(latest)).order_by(
            models.F("latest_review").desc(nulls_last=True), "-first_published_at"
        ).distinct()

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["novels"] = self.get_novels(request)
        context["genres"] = Genre.objects.filter(locale=self.locale)
        context["status_choices"] = NovelPage.STATUS_CHOICES
        context["current_genre"] = request.GET.get("genre", "")
        context["current_status"] = request.GET.get("status", "")
        return context


class NovelGenre(Orderable):
    page = ParentalKey("novels.NovelPage", related_name="novel_genres", on_delete=models.CASCADE)
    genre = models.ForeignKey(Genre, on_delete=models.CASCADE, related_name="+")

    panels = [FieldPanel("genre")]


class NovelPage(AsciiSlugMixin, SiteTemplateMixin, SeoMixin, RoutablePageMixin, Page):
    STATUS_ONGOING, STATUS_COMPLETED, STATUS_HIATUS = "ongoing", "completed", "hiatus"
    STATUS_CHOICES = [
        (STATUS_ONGOING, _("Đang ra")),
        (STATUS_COMPLETED, _("Hoàn thành")),
        (STATUS_HIATUS, _("Tạm ngưng")),
    ]

    original_title = models.CharField(max_length=255, blank=True, verbose_name=_("Tên gốc"))
    novel_author = models.CharField(max_length=255, blank=True, verbose_name=_("Tác giả truyện"))
    cover = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        verbose_name=_("Ảnh bìa"),
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ONGOING,
                              verbose_name=_("Trạng thái"))
    total_chapters = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("Tổng số chương"))
    source_url = models.URLField(blank=True, verbose_name=_("Link nguồn đọc / NXB"))
    overall_score = models.PositiveSmallIntegerField(null=True, blank=True, validators=SCORE_VALIDATORS,
                                                     verbose_name=_("Điểm tổng (1–10)"))
    summary = RichTextField(blank=True, features=["bold", "italic", "link"],
                            verbose_name=_("Tóm tắt (không spoiler)"))

    content_panels = Page.content_panels + [
        FieldPanel("original_title"),
        FieldPanel("novel_author"),
        FieldPanel("cover"),
        InlinePanel("novel_genres", label=_("Thể loại")),
        FieldRowPanel([FieldPanel("status"), FieldPanel("total_chapters"), FieldPanel("overall_score")]),
        FieldPanel("source_url"),
        FieldPanel("summary"),
    ]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    search_fields = Page.search_fields + [
        index.SearchField("original_title"),
        index.SearchField("novel_author"),
        index.SearchField("summary"),
    ]
    override_translatable_fields = [
        SynchronizedField("original_title"),
        SynchronizedField("novel_author"),
        SynchronizedField("cover"),
        SynchronizedField("status"),
        SynchronizedField("total_chapters"),
        SynchronizedField("overall_score"),
        SynchronizedField("source_url"),
        TranslatableField("summary"),
    ]
    parent_page_types = ["novels.NovelIndexPage"]
    subpage_types = ["novels.ReviewPage"]

    class Meta:
        verbose_name = _("Truyện")
        verbose_name_plural = _("Truyện")

    # --- data helpers -------------------------------------------------------
    def get_reviews(self):
        """Published episodes, ordered by episode number (table of contents)."""
        return ReviewPage.objects.live().public().child_of(self).order_by("episode_number")

    def get_genres(self):
        return [ng.genre for ng in self.novel_genres.select_related("genre")]

    def progress(self, reviews=None):
        reviews = list(reviews if reviews is not None else self.get_reviews())
        reviewed_to = max((r.chapter_to or 0 for r in reviews), default=0)
        percent = None
        if self.total_chapters:
            percent = min(100, round(reviewed_to * 100 / self.total_chapters))
        return {"reviewed_to": reviewed_to, "total": self.total_chapters, "percent": percent}

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        reviews = list(self.get_reviews())
        context["reviews"] = reviews
        context["latest_review"] = max(reviews, key=lambda r: r.episode_number) if reviews else None
        context["progress"] = self.progress(reviews)
        context["genres"] = self.get_genres()
        return context

    def get_json_ld(self, request):
        data = {
            "@context": "https://schema.org",
            "@type": "Book",
            "name": self.title,
            "url": self.get_full_url(request),
            "inLanguage": self.locale.language_code,
            "bookFormat": "https://schema.org/EBook",
        }
        if self.original_title:
            data["alternateName"] = self.original_title
        if self.novel_author:
            data["author"] = {"@type": "Person", "name": self.novel_author}
        if self.total_chapters:
            data["numberOfPages"] = self.total_chapters
        genres = [g.name for g in self.get_genres()]
        if genres:
            data["genre"] = genres
        if self.cover:
            data["image"] = self.cover.get_rendition("fill-600x900|format-webp").full_url
        return data

    # --- RSS / Atom ------------------------------------------------------------
    def _feed_items(self):
        return ReviewPage.objects.live().public().child_of(self).order_by("-episode_number")[:50]

    @path("feed/")
    def feed(self, request):
        return ReviewFeed(request, self.title, self.get_full_url(request), self.original_title,
                          self._feed_items())(request)

    @path("feed/atom/")
    def feed_atom(self, request):
        return ReviewFeed(request, self.title, self.get_full_url(request), self.original_title,
                          self._feed_items(), feed_type=Atom1Feed)(request)


class ReviewPageForm(WagtailAdminPageForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and not self.is_bound and self.parent_page is not None:
            for name, value in ReviewPage.next_episode_defaults(self.parent_page).items():
                if name in self.fields:
                    self.initial[name] = value

    def clean(self):
        # The page is not in the tree yet when it is being created, so pass the
        # parent to the model's clean() for the duplicate-episode check.
        if self.parent_page is not None:
            self.instance._validation_parent = self.parent_page
        return super().clean()


class ReviewPage(ArticleImportMixin, AsciiSlugMixin, SiteTemplateMixin, SeoMixin, Page):
    og_type = "article"
    writing_template_kind = "review"
    writing_template_image_field = "cover_override"
    episode_number = models.PositiveIntegerField(verbose_name=_("Số kỳ"))
    chapter_from = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("Từ chương"))
    chapter_to = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("Đến chương"))
    score = models.PositiveSmallIntegerField(null=True, blank=True, validators=SCORE_VALIDATORS,
                                             verbose_name=_("Điểm kỳ này"))
    has_spoiler = models.BooleanField(default=False, verbose_name=_("Có spoiler"))
    date = models.DateField(default=timezone.localdate, verbose_name=_("Ngày xuất bản"))
    author = models.ForeignKey("core.Author", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="+", verbose_name=_("Người viết"))
    cover_override = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        verbose_name=_("Ảnh đại diện (tuỳ chọn)"),
    )
    body = StreamField(ArticleStreamBlock(), blank=True, verbose_name=_("Nội dung"))

    base_form_class = ReviewPageForm
    content_panels = Page.content_panels + [
        WritingTemplatePanel(),
        MultiFieldPanel([
            FieldRowPanel([FieldPanel("episode_number"), FieldPanel("chapter_from"), FieldPanel("chapter_to")]),
            FieldRowPanel([FieldPanel("score"), FieldPanel("has_spoiler")]),
        ], heading=_("Kỳ review")),
        FieldRowPanel([FieldPanel("date"), FieldPanel("author")]),
        FieldPanel("cover_override"),
        FieldPanel("body"),
    ]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    search_fields = Page.search_fields + [index.SearchField("body")]
    override_translatable_fields = [
        SynchronizedField("episode_number"),
        SynchronizedField("chapter_from"),
        SynchronizedField("chapter_to"),
        SynchronizedField("score"),
        SynchronizedField("has_spoiler"),
        SynchronizedField("date"),
        SynchronizedField("author"),
        SynchronizedField("cover_override"),
        TranslatableField("body"),
    ]
    parent_page_types = ["novels.NovelPage"]
    subpage_types = []

    class Meta:
        verbose_name = _("Kỳ review")
        verbose_name_plural = _("Kỳ review")

    @classmethod
    def next_episode_defaults(cls, novel):
        """Prefill for a new episode: continue numbering and chapters from the last one
        (drafts included), keep its author, and use a short ASCII slug."""
        last = cls.objects.child_of(novel).order_by("-episode_number").first()
        number = last.episode_number + 1 if last else 1
        defaults = {"episode_number": number, "slug": f"ky-{number}"}
        if last is not None:
            if last.chapter_to:
                defaults["chapter_from"] = last.chapter_to + 1
            if last.author_id:
                defaults["author"] = last.author_id
        return defaults

    # --- validation --------------------------------------------------------------
    def _get_novel_for_validation(self):
        parent = getattr(self, "_validation_parent", None)
        if parent is None and self.path:
            parent = self.get_parent()
        return parent

    def clean(self):
        super().clean()
        errors = {}
        if self.chapter_from and self.chapter_to and self.chapter_from > self.chapter_to:
            errors["chapter_to"] = _("Chương kết thúc phải lớn hơn hoặc bằng chương bắt đầu.")
        parent = self._get_novel_for_validation()
        if parent is not None and self.episode_number is not None:
            siblings = ReviewPage.objects.child_of(parent).filter(episode_number=self.episode_number)
            if self.pk:
                siblings = siblings.exclude(pk=self.pk)
            if siblings.exists():
                errors["episode_number"] = _("Số kỳ %(n)s đã tồn tại trong truyện này.") % {
                    "n": self.episode_number
                }
        if errors:
            raise ValidationError(errors)

    # --- display helpers ---------------------------------------------------------
    @property
    def novel(self):
        return self.get_parent().specific

    @property
    def display_title(self):
        novel_title = self.get_parent().title if self.path else ""
        label = _("Kỳ")
        text = f"{novel_title} — {label} {self.episode_number}"
        if self.chapter_from and self.chapter_to:
            text += f" ({_('chương')} {self.chapter_from}–{self.chapter_to})"
        return text

    def get_siblings_ordered(self):
        return ReviewPage.objects.live().public().sibling_of(self, inclusive=True).order_by("episode_number")

    def get_previous_episode(self):
        return (
            ReviewPage.objects.live().public().sibling_of(self)
            .filter(episode_number__lt=self.episode_number).order_by("-episode_number").first()
        )

    def get_next_episode(self):
        return (
            ReviewPage.objects.live().public().sibling_of(self)
            .filter(episode_number__gt=self.episode_number).order_by("episode_number").first()
        )

    def get_related(self, limit=4):
        """Other episodes of the same novel first, then reviews of novels sharing a genre.

        Same site + same language follow from the page tree (each locale has its own tree).
        """
        novel = self.novel
        related = list(
            ReviewPage.objects.live().public().sibling_of(self).order_by("-episode_number")[:limit]
        )
        if len(related) < limit:
            genre_keys = [g.translation_key for g in novel.get_genres()]
            if genre_keys:
                index_page = novel.get_parent()
                novel_ids = (
                    NovelPage.objects.live().public().child_of(index_page)
                    .filter(novel_genres__genre__translation_key__in=genre_keys)
                    .exclude(pk=novel.pk).values_list("path", flat=True).distinct()
                )
                q = models.Q()
                for p in novel_ids:
                    q |= models.Q(path__startswith=p)
                if q:
                    more = (
                        ReviewPage.objects.live().public().filter(q).filter(locale=self.locale)
                        .exclude(pk__in=[r.pk for r in related] + [self.pk])
                        .order_by("-first_published_at")[: limit - len(related)]
                    )
                    related += list(more)
        return related

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["novel"] = self.novel
        context["previous_episode"] = self.get_previous_episode()
        context["next_episode"] = self.get_next_episode()
        context["related"] = self.get_related()
        return context

    def get_og_image(self):
        return self.og_image or self.cover_override or self.novel.cover

    @property
    def card_image(self):
        """Image for listing cards: the episode's own picture, else the novel cover."""
        return self.cover_override or self.get_parent().specific.cover

    def get_json_ld(self, request):
        novel = self.novel
        data = {
            "@context": "https://schema.org",
            "@type": "Review",
            "name": str(self.display_title),
            "url": self.get_full_url(request),
            "inLanguage": self.locale.language_code,
            "datePublished": self.date.isoformat(),
            "itemReviewed": {
                "@type": "Book",
                "name": novel.title,
                "url": novel.get_full_url(request),
            },
        }
        if novel.novel_author:
            data["itemReviewed"]["author"] = {"@type": "Person", "name": novel.novel_author}
        if self.author:
            data["author"] = {"@type": "Person", "name": self.author.name}
        score = self.score or novel.overall_score
        if score:
            data["reviewRating"] = {"@type": "Rating", "ratingValue": score, "bestRating": 10, "worstRating": 1}
        return data
