"""Admin hooks: dashboard quick actions, Vietnamese-friendly slugs, Word/Markdown import."""

import logging

from django.contrib import messages
from django.shortcuts import redirect
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from wagtail import hooks
from wagtail.admin.ui.components import Component
from wagtail.admin.widgets import Button
from wagtail.models import Locale
from wagtail.signals import init_new_page
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet
from wagtail_content_import.utils import (
    create_page_from_import,
    is_importing,
    set_importing,
    update_page_from_import,
)

from .content_import import UPLOAD_PICKERS
from .models import WritingTemplate
from .rich_text import register_features
from .writing_templates import (
    apply_template,
    can_save_as_template,
    remember,
    save_as_template_url,
)

logger = logging.getLogger(__name__)

RECENT_NOVELS = 6


class QuickActionsPanel(Component):
    name = "quick_actions"
    order = 50  # Wagtail's own panels start at 100
    template_name = "admin/quick_actions.html"

    def __init__(self, request):
        self.request = request

    def get_context_data(self, parent_context):
        from news.models import CategoryPage, PostPage
        from news.wagtail_hooks import can_add_post, new_post_url
        from novels.models import NovelPage, ReviewPage
        from novels.wagtail_hooks import can_add_episode, new_episode_url

        user = self.request.user
        locale = Locale.get_default()
        novels = []
        for novel in NovelPage.objects.filter(locale=locale).order_by("-latest_revision_created_at"):
            if can_add_episode(novel, user):
                last = ReviewPage.objects.child_of(novel).order_by("-episode_number").first()
                novels.append({
                    "page": novel,
                    "next_number": last.episode_number + 1 if last else 1,
                    "add_url": new_episode_url(novel),
                })
            if len(novels) == RECENT_NOVELS:
                break
        categories = [
            {
                "page": category,
                "post_count": category.numchild,
                "add_url": new_post_url(category),
            }
            for category in CategoryPage.objects.filter(locale=locale).order_by("path")
            if can_add_post(category, user)
        ]
        return {
            "novels": novels,
            "categories": categories,
            "add_novel_url": reverse("novels:choose_parent"),
            "all_novels_url": reverse("novels:index"),
            "add_post_url": reverse("posts:choose_parent"),
            "all_posts_url": reverse("posts:index"),
            "can_add_novel": _can_add(NovelPage, user, locale),
            "can_add_post": _can_add(PostPage, user, locale),
        }


def _can_add(model, user, locale):
    """True if the user may add this page type under at least one allowed parent."""
    from wagtail.models import Page

    parents = Page.objects.type(*model.allowed_parent_page_models()).filter(locale=locale)
    return any(p.permissions_for_user(user).can_add_subpage() for p in parents)


@hooks.register("before_serve_page", order=-100)
def mark_restricted_page_private(page, request, serve_args, serve_kwargs):
    """Runs before Wagtail's own privacy check, so both the password form and the page
    behind it are sent with Cache-Control: private (see CacheControlMiddleware)."""
    if page.get_view_restrictions().exists():
        request.is_restricted_page = True


@hooks.register("construct_homepage_panels")
def add_quick_actions(request, panels):
    panels.append(QuickActionsPanel(request))


@hooks.register("insert_editor_js")
def vietnamese_slug_js():
    return format_html('<script src="{}"></script>', static("js/admin-slug.js"))


# --- Content import: Word (.docx) and Markdown (.md) uploads ------------------------------
# Google Docs comes from the wagtail_content_import.pickers.google app when configured.
@hooks.register("register_content_import_picker", order=10)
def word_import_picker():
    return UPLOAD_PICKERS[0]


@hooks.register("register_content_import_picker", order=11)
def markdown_import_picker():
    return UPLOAD_PICKERS[1]


def _parse_upload(request):
    """Parsed document from an upload picker, None if no file was sent, or False on error."""
    for picker in UPLOAD_PICKERS:
        upload = request.FILES.get(picker.field_name)
        if upload is None:
            continue
        try:
            return picker.read(upload)
        except Exception:
            logger.warning("Content import failed for %s", upload.name, exc_info=True)
            messages.error(request, _("Không đọc được tệp “%(name)s”. Hãy kiểm tra định dạng tệp.") % {"name": upload.name})
            return False
    return None


@hooks.register("before_create_page")
def create_page_from_upload(request, parent_page, page_class):
    if request.method != "POST" or not getattr(page_class, "can_import", False) or is_importing(request):
        return None
    parsed = _parse_upload(request)
    if parsed is None:
        return None
    if parsed is False:
        return redirect(request.get_full_path())
    set_importing(request)
    return create_page_from_import(request, parent_page, page_class, parsed)


@hooks.register("before_edit_page")
def edit_page_from_upload(request, page):
    if request.method != "POST" or not getattr(page.specific_class, "can_import", False) or is_importing(request):
        return None
    parsed = _parse_upload(request)
    if parsed is None:
        return None
    if parsed is False:
        return redirect(request.get_full_path())
    set_importing(request)
    return update_page_from_import(request, page.specific, parsed)


@hooks.register("register_rich_text_features")
def register_custom_rich_text_features(features):
    """Highlight, callout box and word count for Draftail (core/rich_text.py)."""
    register_features(features)


# --- writing templates (core/writing_templates.py) --------------------------------------------
@hooks.register("before_create_page")
def remember_writing_template(request, parent_page, page_class):
    """Note the ?mau=<id> template; init_new_page then copies its body into the new page."""
    remember(request, page_class)


init_new_page.connect(apply_template, dispatch_uid="core.writing_templates.apply_template")


class WritingTemplateViewSet(SnippetViewSet):
    model = WritingTemplate

    icon = "doc-full"
    menu_label = gettext_lazy("Mẫu bài viết")
    menu_order = 250
    add_to_admin_menu = True
    list_display = ["name", "kind", "description"]
    list_filter = ["kind"]


register_snippet(WritingTemplateViewSet)


# --- "Lưu làm mẫu": save a page as a writing template -------------------------------------
@hooks.register("register_admin_urls")
def register_writing_template_urls():
    from django.urls import path

    from .admin_views import SaveAsTemplateView

    return [
        path("mau-bai-viet/tu-trang/<int:page_id>/", SaveAsTemplateView.as_view(),
             name="writing_template_from_page"),
    ]


def _save_as_template_button(page, user, priority):
    if can_save_as_template(page, user):
        yield Button(
            gettext_lazy("Lưu làm mẫu"), save_as_template_url(page),
            icon_name="doc-full", priority=priority,
        )


@hooks.register("register_page_header_buttons")
def save_as_template_header_button(page, user, view_name=None, next_url=None):
    yield from _save_as_template_button(page, user, priority=35)


@hooks.register("register_page_listing_more_buttons")
def save_as_template_listing_button(page, user, next_url=None):
    yield from _save_as_template_button(page, user, priority=25)
