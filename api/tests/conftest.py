import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def other_user(db):
    return User.objects.create_user(username="someoneelse", password="brake-fluid-2026")
