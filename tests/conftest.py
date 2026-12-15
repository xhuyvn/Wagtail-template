import io

import pytest
from django.core.management import call_command
from django.test import Client
from wagtail.models import Locale


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Build both sites + English translations once for the whole test session."""
    with django_db_blocker.unblock():
        call_command("setup_sites", stdout=io.StringIO())


@pytest.fixture
def client_a():
    return Client(HTTP_HOST="domaina.com")


@pytest.fixture
def client_b():
    return Client(HTTP_HOST="domainb.com")


@pytest.fixture
def vi(db):
    return Locale.objects.get(language_code="vi")


@pytest.fixture
def en(db):
    return Locale.objects.get(language_code="en")


@pytest.fixture
def novel(db, vi):
    from novels.models import NovelPage

    return NovelPage.objects.get(slug="truyen-mau", locale=vi)


@pytest.fixture
def superuser(db):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.create_superuser("admin", "admin@example.com", "correct-horse-battery")
