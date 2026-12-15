import pytest

from src.main import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200


def test_get_drivers(client):
    response = client.get("/drivers")

    assert response.status_code == 200


def test_get_available_drivers(client):
    response = client.get("/drivers?available=true")

    assert response.status_code == 200


def test_get_trucks(client):
    response = client.get("/trucks")

    assert response.status_code == 200


def test_get_available_trucks(client):
    response = client.get("/trucks?available=true")

    assert response.status_code == 200


def test_missing_order_id(client):
    response = client.post(
        "/orders/route",
        json={}
    )

    assert response.status_code == 400


def test_unknown_order(client):
    response = client.post(
        "/orders/route",
        json={"order_id": "O9999"}
    )

    assert response.status_code == 200
    assert response.json["routed"] is False


def test_get_assignments(client):
    response = client.get("/assignments")

    assert response.status_code == 200