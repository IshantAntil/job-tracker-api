import pytest
from app import create_app


@pytest.fixture()
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    return app.test_client()


def payload(**overrides):
    data = {"company": "Example Co", "role": "Junior Developer", "status": "applied"}
    data.update(overrides)
    return data


def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_create_application(client):
    res = client.post("/applications", json=payload())
    assert res.status_code == 201
    assert res.get_json()["company"] == "Example Co"


def test_create_requires_company_and_role(client):
    res = client.post("/applications", json={"status": "applied"})
    assert res.status_code == 422
    assert set(res.get_json()["errors"]) == {"company", "role"}


def test_invalid_status_rejected(client):
    assert client.post("/applications", json=payload(status="unknown")).status_code == 422


def test_filter_by_status_and_company(client):
    client.post("/applications", json=payload())
    client.post("/applications", json=payload(company="Other Ltd", status="interview"))
    rows = client.get("/applications?status=interview").get_json()
    assert [r["company"] for r in rows] == ["Other Ltd"]
    assert len(client.get("/applications?company=example").get_json()) == 1


def test_update_status(client):
    item = client.post("/applications", json=payload()).get_json()
    res = client.patch(f"/applications/{item['id']}", json={"status": "offer"})
    assert res.get_json()["status"] == "offer"


def test_delete_and_stats(client):
    item = client.post("/applications", json=payload()).get_json()
    assert client.get("/stats").get_json()["total"] == 1
    assert client.delete(f"/applications/{item['id']}").status_code == 204
    assert client.get(f"/applications/{item['id']}").status_code == 404



def test_patch_empty_body_is_noop_and_unknown_id_404(client):
    created = client.post("/applications", json=payload()).get_json()
    app_id = created["id"]

    # An empty PATCH has nothing to update, so the row is left as-is.
    res = client.patch(f"/applications/{app_id}", json={})
    assert res.status_code == 200
    assert res.get_json()["status"] == "applied"

    # Updating an application that does not exist is a 404, not a create.
    res = client.patch("/applications/999", json={"status": "offer"})
    assert res.status_code == 404

    # The original row is unchanged by either request.
    row = client.get(f"/applications/{app_id}").get_json()
    assert row["status"] == "applied"


def test_create_trims_whitespace_and_rejects_non_json(client):
    res = client.post(
        "/applications",
        json={"company": "  Northwind Labs  ", "role": "  QA Tester  "},
    )
    assert res.status_code == 201
    created = res.get_json()
    assert created["company"] == "Northwind Labs"
    assert created["role"] == "QA Tester"

    res = client.post(
        "/applications", data="company=Acme", content_type="text/plain"
    )
    assert res.status_code == 422


def test_combined_status_and_company_filter(client):
    client.post("/applications", json=payload())
    client.post("/applications", json=payload(status="interview"))
    client.post("/applications", json=payload(company="Other Ltd", status="interview"))
    rows = client.get("/applications?status=interview&company=example").get_json()
    assert [r["company"] for r in rows] == ["Example Co"]
    assert rows[0]["status"] == "interview"


def test_delete_unknown_id_returns_404(client):
    assert client.delete("/applications/999").status_code == 404



def test_stats_counts_each_status_including_zero(client):
    client.post("/applications", json=payload())
    client.post("/applications", json=payload(status="interview"))
    client.post("/applications", json=payload(company="Other Ltd", status="interview"))

    data = client.get("/stats").get_json()

    assert data["total"] == 3
    assert data["by_status"]["applied"] == 1
    assert data["by_status"]["interview"] == 2
    assert data["by_status"]["offer"] == 0

def test_patch_can_correct_applied_on(client):
    created = client.post("/applications", json=payload()).get_json()
    res = client.patch(f"/applications/{created['id']}", json={"applied_on": "2026-01-15"})
    assert res.status_code == 200
    assert res.get_json()["applied_on"] == "2026-01-15"
    bad = client.patch(f"/applications/{created['id']}", json={"applied_on": "15/01/2026"})
    assert bad.status_code == 422
    assert "applied_on" in bad.get_json()["errors"]








def test_patch_rejects_blank_fields_and_bad_status(client):
    created = client.post("/applications", json=payload()).get_json()
    url = f"/applications/{created['id']}"

    # Blank company/role on a partial update must not wipe the stored values.
    for field in ("company", "role"):
        res = client.patch(url, json={field: "   "})
        assert res.status_code == 422
        assert field in res.get_json()["errors"]

    res = client.patch(url, json={"status": "unknown"})
    assert res.status_code == 422
    assert "status" in res.get_json()["errors"]

    row = client.get(url).get_json()
    assert row["company"] == "Example Co"
    assert row["role"] == "Junior Developer"
    assert row["status"] == "applied"



def test_search_matches_role_case_insensitively(client):
    client.post("/applications", json=payload())
    client.post("/applications", json=payload(company="Other Ltd", role="QA Analyst"))
    rows = client.get("/applications?q=qa analyst").get_json()
    assert [r["company"] for r in rows] == ["Other Ltd"]



def test_search_with_no_matches_returns_empty_list(client):
    client.post("/applications", json=payload())
    res = client.get("/applications?q=no-such-company")
    assert res.status_code == 200
    assert res.get_json() == []



def test_status_is_normalized_on_create(client):
    res = client.post("/applications", json=payload(status=" Interview "))
    assert res.status_code == 201
    assert res.get_json()["status"] == "interview"


def test_get_unknown_application_returns_404(client):
    res = client.get("/applications/9999")
    assert res.status_code == 404
    






def test_patch_normalizes_status_and_keeps_other_fields(client):
    created = client.post("/applications", json=payload()).get_json()
    url = f"/applications/{created['id']}"
    res = client.patch(url, json={"status": " Offer "})
    assert res.status_code == 200
    row = res.get_json()
    assert row["status"] == "offer"
    assert row["company"] == "Example Co"
    assert row["role"] == "Junior Developer"
    assert client.get(url).get_json()["status"] == "offer"



def test_deleted_application_is_gone_from_list_and_detail(client):
    created = client.post("/applications", json=payload()).get_json()
    url = f"/applications/{created['id']}"
    assert client.delete(url).status_code in (200, 204)
    assert client.get(url).status_code == 404
    assert client.get("/applications").get_json() == []



def test_search_and_status_filters_apply_together(client):
    client.post("/applications", json=payload())
    client.post("/applications", json=payload(company="Example Labs", role="QA Analyst", status="interview"))
    client.post("/applications", json=payload(company="Other Ltd", status="interview"))
    rows = client.get("/applications?q=example&status=interview").get_json()
    assert [r["company"] for r in rows] == ["Example Labs"]
    assert rows[0]["status"] == "interview"



def test_get_application_by_id_returns_created_fields(client):
    created = client.post("/applications", json=payload(location="Toronto, ON")).get_json()
    res = client.get(f"/applications/{created['id']}")
    assert res.status_code == 200
    row = res.get_json()
    assert row["id"] == created["id"]
    assert row["company"] == "Example Co"
    assert row["role"] == "Junior Developer"
    assert row["location"] == "Toronto, ON"
    assert row["status"] == "applied"



def test_patch_unknown_application_returns_404(client):
    res = client.patch("/applications/9999", json={"status": "offer"})
    assert res.status_code == 404


def test_create_without_status_defaults_to_applied(client):
    res = client.post("/applications", json={"company": "Northwind", "role": "QA Analyst"})
    assert res.status_code == 201
    assert res.get_json()["status"] == "applied"


def test_list_orders_by_applied_on_newest_first(client):
    client.post("/applications", json=payload(company="Older Co", applied_on="2026-01-10"))
    client.post("/applications", json=payload(company="Newer Co", applied_on="2026-02-01"))
    rows = client.get("/applications").get_json()
    assert [r["company"] for r in rows] == ["Newer Co", "Older Co"]
    assert rows[0]["applied_on"] == "2026-02-01"


def test_filter_by_status_with_no_matches_returns_empty_list(client):
    client.post("/applications", json=payload())
    res = client.get("/applications?status=offer")
    assert res.status_code == 200
    assert res.get_json() == []







def test_company_filter_is_case_insensitive_partial_match(client):
    client.post("/applications", json=payload(company="Northwind Traders"))
    client.post("/applications", json=payload(company="Example Co"))
    rows = client.get("/applications?company=northwind").get_json()
    assert [r["company"] for r in rows] == ["Northwind Traders"]



def test_search_matches_role_text(client):
    client.post("/applications", json=payload(company="Example Co", role="QA Analyst"))
    client.post("/applications", json=payload(company="Other Ltd", role="Junior Developer"))
    rows = client.get("/applications?q=qa%20analyst").get_json()
    assert [r["company"] for r in rows] == ["Example Co"]
    assert rows[0]["role"] == "QA Analyst"


def test_patch_location_only_keeps_other_fields(client):
    created = client.post("/applications", json=payload(location="Toronto, ON")).get_json()
    res = client.patch(f"/applications/{created['id']}", json={"location": "Remote, Canada"})
    assert res.status_code == 200
    row = res.get_json()
    assert row["location"] == "Remote, Canada"
    assert row["company"] == created["company"]
    assert row["role"] == created["role"]
    assert row["status"] == created["status"]











def test_list_is_empty_before_any_applications(client):
    res = client.get("/applications")
    assert res.status_code == 200
    assert res.get_json() == []



def test_patch_role_only_keeps_other_fields(client):
    created = client.post(
        "/applications",
        json=payload(location="Toronto, ON", notes="referral", status="interview"),
    ).get_json()
    res = client.patch(f"/applications/{created['id']}", json={"role": "QA Analyst"})
    assert res.status_code == 200
    row = res.get_json()
    assert row["role"] == "QA Analyst"
    assert row["company"] == created["company"]
    assert row["location"] == "Toronto, ON"
    assert row["notes"] == "referral"
    assert row["status"] == "interview"
