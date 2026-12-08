import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()


@pytest.mark.django_db
def test_registering_creates_user_logs_in_and_lands_on_garage(client):
    response = client.post(
        reverse("accounts:register"),
        {
            "username": "wrxowner",
            "password1": "brake-fluid-2026",
            "password2": "brake-fluid-2026",
        },
    )

    assert User.objects.filter(username="wrxowner").exists()
    assert response.status_code == 302
    assert response.url == reverse("garage:vehicle_list")

    garage = client.get(reverse("garage:vehicle_list"))
    assert garage.status_code == 200
    assert garage.wsgi_request.user.username == "wrxowner"


@pytest.mark.django_db
def test_logout_only_happens_on_post(client):
    user = User.objects.create_user(username="wrxowner", password="brake-fluid-2026")
    client.force_login(user)
    garage_url = reverse("garage:vehicle_list")

    get_response = client.get(reverse("accounts:logout"))
    assert get_response.status_code == 405
    assert client.get(garage_url).status_code == 200  # still logged in

    post_response = client.post(reverse("accounts:logout"))
    assert post_response.status_code == 302
    assert post_response.url == reverse("accounts:login")
    assert client.get(garage_url).status_code == 302  # now logged out


def test_custom_user_model_is_active():
    from accounts.models import User as AccountsUser

    assert User is AccountsUser


@pytest.mark.django_db
def test_registration_rejects_mismatched_passwords(client):
    response = client.post(
        reverse("accounts:register"),
        {"username": "wrxowner", "password1": "brake-fluid-2026", "password2": "different-2026"},
    )

    assert response.status_code == 200
    assert not User.objects.filter(username="wrxowner").exists()
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_login_returns_to_next_page(client):
    User.objects.create_user(username="wrxowner", password="brake-fluid-2026")

    response = client.post(
        f"{reverse('accounts:login')}?next=/vehicles/",
        {"username": "wrxowner", "password": "brake-fluid-2026", "next": "/vehicles/"},
    )

    assert response.status_code == 302
    assert response.url == "/vehicles/"


@pytest.mark.django_db
def test_login_with_wrong_password_stays_on_form(client):
    User.objects.create_user(username="wrxowner", password="brake-fluid-2026")

    response = client.post(
        reverse("accounts:login"), {"username": "wrxowner", "password": "wrong-password"}
    )

    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_navbar_links_depend_on_login_state(client):
    anonymous = client.get(reverse("accounts:login")).content.decode()
    assert reverse("accounts:register") in anonymous
    assert reverse("accounts:logout") not in anonymous

    client.force_login(User.objects.create_user(username="wrxowner", password="x-2026-pass"))
    logged_in = client.get(reverse("garage:vehicle_list")).content.decode()
    assert f'action="{reverse("accounts:logout")}"' in logged_in
    assert 'method="post"' in logged_in
    assert "wrxowner" in logged_in
