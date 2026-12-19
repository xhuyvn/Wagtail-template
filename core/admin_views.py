"""Admin views of the core app (mounted by register_admin_urls in core/wagtail_hooks.py)."""

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.generic import FormView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin
from wagtail.models import Page

from .models import WritingTemplate
from .writing_templates import (
    can_save_as_template,
    make_template_from_page,
    save_as_template_url,
    template_kind,
    unique_template_name,
)


class SaveAsTemplateForm(forms.Form):
    name = forms.CharField(max_length=100, label=gettext_lazy("Tên mẫu"))
    kind = forms.ChoiceField(choices=WritingTemplate.KIND_CHOICES, label=gettext_lazy("Dùng cho"))
    description = forms.CharField(max_length=255, required=False, label=gettext_lazy("Mô tả"))

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if WritingTemplate.objects.filter(name=name).exists():
            raise forms.ValidationError(_("Đã có mẫu tên này. Hãy đặt tên khác."))
        return name


class SaveAsTemplateView(WagtailAdminTemplateMixin, FormView):
    """"Lưu làm mẫu": copy a review episode's or post's body into a new WritingTemplate."""

    form_class = SaveAsTemplateForm
    template_name = "wagtailadmin/generic/form.html"
    header_icon = "doc-full"

    def dispatch(self, request, page_id):
        self.page = get_object_or_404(Page, pk=page_id).specific
        if not can_save_as_template(self.page, request.user):
            raise PermissionDenied
        return super().dispatch(request, page_id)

    def get_page_title(self):
        return _("Lưu làm mẫu")

    def get_page_subtitle(self):
        return self.page.get_admin_display_title()

    def get_breadcrumbs_items(self):
        return self.breadcrumbs_items + [
            {"url": reverse("wagtailadmin_pages:edit", args=(self.page.pk,)),
             "label": self.page.get_admin_display_title()},
            {"url": "", "label": self.get_page_title()},
        ]

    def get_initial(self):
        return {
            "name": unique_template_name(self.page.get_admin_display_title()),
            "kind": template_kind(type(self.page)),
        }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            action_url=save_as_template_url(self.page),
            submit_button_label=_("Lưu làm mẫu"),
            submit_button_active_label=_("Đang lưu…"),
        )
        return context

    def form_valid(self, form):
        template = make_template_from_page(
            self.page, form.cleaned_data["name"], form.cleaned_data["kind"],
            form.cleaned_data["description"],
        )
        messages.success(
            self.request,
            _("Đã lưu “%(page)s” thành mẫu “%(name)s”.") % {
                "page": self.page.get_admin_display_title(), "name": template.name},
        )
        return redirect("wagtailsnippets_core_writingtemplate:edit", template.pk)
