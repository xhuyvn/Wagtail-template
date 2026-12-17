"""Admin shortcuts for site A: a "Truyện" listing and a one-click "new episode" button."""

from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.ui.tables import Column
from wagtail.admin.viewsets.pages import PageListingViewSet
from wagtail.admin.widgets import ListingButton
from wagtail.models import Locale

from .models import NovelPage, ReviewPage


def new_episode_url(novel):
    return reverse("wagtailadmin_pages:add", args=("novels", "reviewpage", novel.pk))


def can_add_episode(novel, user):
    # Episodes are written in the default language; other languages come from "Translate",
    # which keeps them in sync with the original.
    return novel.locale_id == Locale.get_default().pk and novel.permissions_for_user(user).can_add_subpage()


class LatestEpisodeColumn(Column):
    def get_value(self, instance):
        last = ReviewPage.objects.child_of(instance).order_by("-episode_number").first()
        if last is None:
            return "—"
        return format_html(
            '<a href="{}">{} {}</a>',
            reverse("wagtailadmin_pages:edit", args=(last.pk,)),
            _("Kỳ"),
            last.episode_number,
        )


class NovelListingViewSet(PageListingViewSet):
    model = NovelPage
    icon = "folder-open-inverse"
    menu_label = _("Truyện")
    menu_order = 110
    add_to_admin_menu = True
    name = "novels"
    columns = [
        *PageListingViewSet.index_view_class.base_columns,
        Column("status", label=_("Trạng thái"), accessor="get_status_display", width="10%"),
        Column("numchild", label=_("Số kỳ"), width="8%"),
        LatestEpisodeColumn("latest_episode", label=_("Kỳ mới nhất"), width="10%"),
    ]


@hooks.register("register_admin_viewset")
def register_novel_listing():
    return NovelListingViewSet()


@hooks.register("register_page_listing_buttons")
def new_episode_button(page, user, next_url=None, **kwargs):
    """'+ Kỳ mới' next to a novel in the page explorer."""
    if isinstance(page.specific_deferred, NovelPage) and can_add_episode(page, user):
        yield ListingButton(
            _("+ Kỳ mới"), new_episode_url(page), icon_name="plus", priority=5,
            attrs={"aria-label": _("Thêm kỳ review mới cho %(title)s") % {"title": page.get_admin_display_title()}},
        )
