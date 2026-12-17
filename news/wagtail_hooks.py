"""Admin shortcuts for site B: a "Bài viết" listing with a category filter and a one-click
"+ Bài mới" button on each category."""

import django_filters
from django.db.models import Q
from django.forms import CheckboxSelectMultiple
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.ui.tables import BooleanColumn, Column
from wagtail.admin.views.pages.listing import PageFilterSet
from wagtail.admin.viewsets.pages import PageListingViewSet
from wagtail.admin.widgets import ListingButton
from wagtail.models import Locale

from .models import CategoryPage, PostPage


def new_post_url(category):
    return reverse("wagtailadmin_pages:add", args=("news", "postpage", category.pk))


def can_add_post(category, user):
    # Posts are written in the default language; other languages come from "Translate".
    return category.locale_id == Locale.get_default().pk and category.permissions_for_user(user).can_add_subpage()


class PostFilterSet(PageFilterSet):
    category = django_filters.ModelMultipleChoiceFilter(
        label=_("Chuyên mục"),
        queryset=lambda request: CategoryPage.objects.select_related("locale").order_by("locale_id", "path"),
        widget=CheckboxSelectMultiple,
        method="filter_category",
    )

    def filter_category(self, queryset, name, categories):
        if not categories:
            return queryset
        children = Q()
        for category in categories:
            children |= Q(path__startswith=category.path, depth=category.depth + 1)
        return queryset.filter(children)

    class Meta(PageFilterSet.Meta):
        model = PostPage


class PostListingViewSet(PageListingViewSet):
    model = PostPage
    icon = "doc-full"
    menu_label = _("Bài viết")
    menu_order = 120
    add_to_admin_menu = True
    name = "posts"
    filterset_class = PostFilterSet
    columns = [
        *PageListingViewSet.index_view_class.base_columns,
        Column("date", label=_("Ngày xuất bản"), width="12%"),
        BooleanColumn("is_featured", label=_("Tin nổi bật"), width="10%"),
    ]


@hooks.register("register_admin_viewset")
def register_post_listing():
    return PostListingViewSet()


@hooks.register("register_page_listing_buttons")
def new_post_button(page, user, next_url=None, **kwargs):
    """'+ Bài mới' next to a category in the page explorer."""
    if isinstance(page.specific_deferred, CategoryPage) and can_add_post(page, user):
        yield ListingButton(
            _("+ Bài mới"), new_post_url(page), icon_name="plus", priority=5,
            attrs={"aria-label": _("Viết bài mới trong %(title)s") % {"title": page.get_admin_display_title()}},
        )
