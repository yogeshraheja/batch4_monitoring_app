def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_dashboard_renders_when_authenticated(auth_client):
    response = auth_client.get("/dashboard")
    assert response.status_code == 200
    assert b"This machine" in response.data