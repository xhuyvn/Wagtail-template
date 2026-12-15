from django.conf import settings
from core.models import get_template_set


def site_context(request):
    # The current Site is exposed in templates via {% wagtail_site as current_site %} (skeleton.html).
    template_set = get_template_set(request)
    return {
        "template_set": template_set,
        "base_template": f"{template_set}/base.html",
        "TAILWIND_USE_CDN": settings.TAILWIND_USE_CDN,
    }
