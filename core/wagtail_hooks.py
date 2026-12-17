"""Admin hooks: the dashboard 'Quick actions' panel and Vietnamese-friendly slugs."""

from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html
from wagtail import hooks
from wagtail.admin.ui.components import Component
from wagtail.models import Locale

RECENT_NOVELS = 6


class QuickActionsPanel(Component):
    name = "quick_actions"
    order = 50  # Wagtail's own panels start at 100
    template_name = "admin/quick_actions.html"

    def __init__(self, request):
        self.request = request

    def get_context_data(self, parent_context):
        from news.models import PostPage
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
        return {
            "novels": novels,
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


@hooks.register("construct_homepage_panels")
def add_quick_actions(request, panels):
    panels.append(QuickActionsPanel(request))


@hooks.register("insert_editor_js")
def vietnamese_slug_js():
    return format_html('<script src="{}"></script>', static("js/admin-slug.js"))
