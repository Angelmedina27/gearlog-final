from django.urls import reverse


def test_anonymous_visitor_is_redirected_to_login_with_next(client):
    response = client.get(reverse("garage:vehicle_list"))

    assert response.status_code == 302
    assert response.url == f"{reverse('accounts:login')}?next=/vehicles/"


def test_root_redirects_to_vehicle_list(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response.url == reverse("garage:vehicle_list")
