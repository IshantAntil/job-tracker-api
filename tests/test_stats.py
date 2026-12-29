import pytest

from app import app, db


@pytest.fixture()
def client(tmp_path):
    app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'test.db'}")
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _add(client, company, status):
    response = client.post("/applications", json={"company": company, "role": "Developer", "status": status})
    assert response.status_code == 201


def test_stats_counts_applications_by_status(client):
    _add(client, "Acme", "applied")
    _add(client, "Beta", "applied")
    _add(client, "Gamma", "interview")

    response = client.get("/stats")

    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 3
    assert data["by_status"]["applied"] == 2
    assert data["by_status"]["interview"] == 1
    assert data["by_status"]["offer"] == 0


def test_stats_is_empty_before_any_applications(client):
    response = client.get("/stats")

    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 0
    assert data["by_status"]
    assert all(count == 0 for count in data["by_status"].values())
