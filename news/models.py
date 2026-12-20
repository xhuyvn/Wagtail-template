from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from modelcluster.contrib.taggit import ClusterTaggableManager
from modelcluster.fields import ParentalKey
from taggit.models import TaggedItemBase
from wagtail.admin.panels import FieldPanel, FieldRowPanel
from wagtail.fields import RichTextField, StreamField
from wagtail.models import Page
from wagtail.search import index
from wagtail_localize.fields import SynchronizedField, TranslatableField

from core.blocks import ArticleStreamBlock
from core.models import SeoMixin, SiteTemplateMixin
from core.content_import import ArticleImportMixin
from core.slugs import AsciiSlugMixin
from core.writing_templates import WritingTemplatePanel


class NewsHomePage(AsciiSlugMixin, SiteTemplateMixin, SeoMixin, Page):
    intro = RichTextField(blank=True)

    content_panels = Page.content_panels + [FieldPanel("intro")]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    parent_page_types = ["wagtailcore.Page"]
    subpage_types = ["news.CategoryPage"]
    max_count_per_parent = 1

    class Meta:
        verbose_name = _("Trang chủ báo (Site B)")
        verbose_name_plural = _("Trang chủ báo (Site B)")

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        posts = PostPage.objects.live().public().descendant_of(self).select_related("feed_image")
        context["featured_posts"] = posts.filter(is_featured=True).order_by("-date", "-first_published_at")[:5]
        context["latest_posts"] = posts.order_by("-date", "-first_published_at")[:10]
        # Cover story: the newest featured post, else the newest post; the latest grid leaves it out.
        lead = next(iter(context["featured_posts"]), None) or next(iter(context["latest_posts"]), None)
        context["lead_post"] = lead
        context["latest_grid"] = [p for p in context["latest_posts"] if lead is None or p.pk != lead.pk][:8]
        categories = CategoryPage.objects.live().public().child_of(self)
        context["category_blocks"] = [
            {"category": cat, "posts": posts.child_of(cat).order_by("-date", "-first_published_at")[:4]}
            for cat in categories
        ]
        return context


class CategoryPage(AsciiSlugMixin, SiteTemplateMixin, SeoMixin, Page):
    intro = RichTextField(blank=True)
    posts_per_page = 12

    content_panels = Page.content_panels + [FieldPanel("intro")]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    parent_page_types = ["news.NewsHomePage"]
    subpage_types = ["news.PostPage"]

    class Meta:
        verbose_name = _("Chuyên mục")
        verbose_name_plural = _("Chuyên mục")

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        posts = PostPage.objects.live().public().child_of(self).select_related("feed_image")
        featured = list(posts.filter(is_featured=True).order_by("-date")[:3])
        others = posts.exclude(pk__in=[p.pk for p in featured]).order_by("-date", "-first_published_at")
        paginator = Paginator(others, self.posts_per_page)
        try:
            page_obj = paginator.page(request.GET.get("page", 1))
        except PageNotAnInteger:
            page_obj = paginator.page(1)
        except EmptyPage:
            page_obj = paginator.page(paginator.num_pages)
        context["featured_posts"] = featured if page_obj.number == 1 else []
        context["posts"] = page_obj
        context["categories"] = CategoryPage.objects.live().public().sibling_of(self, inclusive=True)
        context["latest_posts"] = (
            PostPage.objects.live().public().descendant_of(self.get_parent())
            .order_by("-date", "-first_published_at")[:5]
        )
        return context


class PostPageTag(TaggedItemBase):
    content_object = ParentalKey("news.PostPage", related_name="tagged_items", on_delete=models.CASCADE)


class PostPage(ArticleImportMixin, AsciiSlugMixin, SiteTemplateMixin, SeoMixin, Page):
    og_type = "article"
    writing_template_kind = "post"
    writing_template_image_field = "feed_image"
    date = models.DateField(default=timezone.localdate, verbose_name=_("Ngày xuất bản"))
    author = models.ForeignKey("core.Author", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="+", verbose_name=_("Tác giả"))
    feed_image = models.ForeignKey("wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name=_("Ảnh đại diện"))
    is_featured = models.BooleanField(default=False, verbose_name=_("Tin nổi bật"))
    tags = ClusterTaggableManager(through=PostPageTag, blank=True)
    body = StreamField(ArticleStreamBlock(), blank=True, verbose_name=_("Nội dung"))

    content_panels = Page.content_panels + [
        WritingTemplatePanel(),
        FieldRowPanel([FieldPanel("date"), FieldPanel("author"), FieldPanel("is_featured")]),
        FieldPanel("feed_image"),
        FieldPanel("tags"),
        FieldPanel("body"),
    ]
    promote_panels = Page.promote_panels + SeoMixin.seo_panels
    search_fields = Page.search_fields + [index.SearchField("body")]
    override_translatable_fields = [
        SynchronizedField("date"),
        SynchronizedField("author"),
        SynchronizedField("feed_image"),
        SynchronizedField("is_featured"),
        SynchronizedField("tags"),
        TranslatableField("body"),
    ]
    parent_page_types = ["news.CategoryPage"]
    subpage_types = []

    class Meta:
        verbose_name = _("Bài viết")
        verbose_name_plural = _("Bài viết")

    def get_related(self, limit=4):
        home = self.get_parent().get_parent()
        base = (
            PostPage.objects.live().public().descendant_of(home).filter(locale=self.locale)
            .exclude(pk=self.pk).select_related("feed_image")
        )
        tag_ids = list(self.tags.values_list("id", flat=True))
        related = []
        if tag_ids:
            related = list(
                base.filter(tagged_items__tag_id__in=tag_ids).distinct().order_by("-date")[:limit]
            )
        if len(related) < limit:
            related += list(
                base.child_of(self.get_parent()).exclude(pk__in=[p.pk for p in related])
                .order_by("-date")[: limit - len(related)]
            )
        return related[:limit]

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["category"] = self.get_parent().specific
        context["related"] = self.get_related()
        return context

    def get_og_image(self):
        return self.og_image or self.feed_image

    def get_json_ld(self, request):
        data = {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": self.seo_title or self.title,
            "url": self.get_full_url(request),
            "inLanguage": self.locale.language_code,
            "datePublished": self.date.isoformat(),
        }
        if self.last_published_at:
            data["dateModified"] = self.last_published_at.isoformat()
        if self.author:
            data["author"] = {"@type": "Person", "name": self.author.name}
        image = self.get_og_image()
        if image:
            data["image"] = image.get_rendition("fill-1200x630|format-webp").full_url
        return data
