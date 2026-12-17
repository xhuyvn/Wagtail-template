"""Admin shortcuts for site B: a flat "Bài viết" listing across every category."""

from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.ui.tables import BooleanColumn, Column
from wagtail.admin.viewsets.pages import PageListingViewSet

from .models import PostPage


class PostListingViewSet(PageListingViewSet):
    model = PostPage
    icon = "doc-full"
    menu_label = _("Bài viết")
    menu_order = 120
    add_to_admin_menu = True
    name = "posts"
    columns = [
        *PageListingViewSet.index_view_class.base_columns,
        Column("date", label=_("Ngày xuất bản"), width="12%"),
        BooleanColumn("is_featured", label=_("Tin nổi bật"), width="10%"),
    ]


@hooks.register("register_admin_viewset")
def register_post_listing():
    return PostListingViewSet()
