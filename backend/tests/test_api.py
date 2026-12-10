from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from threading import Barrier

import pytest
from sqlalchemy import text

from app.config.settings import settings


API = settings.API_V1_STR


def current_date(database):
    with database.connect() as connection:
        return connection.scalar(text("SELECT CURRENT_DATE"))


def create_request(client, database, *, group="O+", units=1):
    payload = {
        "hospitalName": "Integration Test Hospital",
        "bloodGroup": group,
        "units": units,
        "priority": "Emergency",
        "requiredDate": (current_date(database) + timedelta(days=1)).isoformat(),
        "reason": "Integration test",
    }
    response = client.post(f"{API}/requests", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def donor_payload(database, *, age_days):
    today = current_date(database)
    return {
        "firstName": "Integration",
        "lastName": "Donor",
        "dob": (today - timedelta(days=age_days)).isoformat(),
        "gender": "Other",
        "bloodGroup": "B+",
        "contact": "5550100",
        "bloodPressure": "120/80",
        "hemoglobin": 14.0,
        "quantity": 450,
        "donationDateTime": datetime.combine(today, time(12)).isoformat(),
    }


def test_demo_login_returns_bearer_token(client):
    response = client.post(
        f"{API}/auth/login", json={"email": "admin@bloodbank.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_rejects_malformed_email(client):
    response = client.post(f"{API}/auth/login", json={"email": "invalid", "password": "unused"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "email"]


def test_dashboard_stats_read_database_views(client):
    response = client.get(f"{API}/dashboard/stats")
    assert response.status_code == 200
    stats = response.json()
    assert stats["total_donors"] == 2
    assert stats["available_blood_units"] == 4
    assert stats["available_blood_ml"] == 1800
    assert stats["pending_requests"] == 1
    assert stats["accepted_requests"] == 1


def test_emergency_request_appears_on_dashboard_and_request_list(client, database):
    created = create_request(client, database)
    assert created["status"] == "Pending"
    assert created["priority"] == "Emergency"
    assert created["units"] == 1

    requests = client.get(f"{API}/requests")
    recent = client.get(f"{API}/dashboard/recent-requests")
    assert requests.status_code == recent.status_code == 200
    assert created in requests.json()
    assert [
        (row["hospital"], row["blood"], row["units"]) for row in recent.json()
    ] == [("Integration Test Hospital", "O+", 1)]


def test_stock_excludes_expired_units_and_reflects_status_updates(client):
    stock_url = f"{API}/inventory/stock"
    units_url = f"{API}/inventory/units"
    initial_stock = client.get(stock_url)
    units = client.get(units_url)
    assert initial_stock.status_code == units.status_code == 200
    assert {"blood_group": "O+", "total_units": 1, "total_ml": 450} in initial_stock.json()
    group_o_positive = [row for row in units.json() if row["blood_group"] == "O+"]
    assert {row["status"] for row in group_o_positive} == {"AVAILABLE", "EXPIRED"}
    available, = [row for row in group_o_positive if row["status"] == "AVAILABLE"]

    updated = client.patch(f"{units_url}/{available['id']}", json={"status": "RESERVED"})
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "RESERVED"
    stock = client.get(stock_url)
    assert stock.status_code == 200
    assert all(row["blood_group"] != "O+" for row in stock.json())


def test_register_donor_creates_donation_and_stock_unit(client, database):
    response = client.post(f"{API}/donors", json=donor_payload(database, age_days=30 * 365))
    assert response.status_code == 200, response.text
    donor = response.json()
    assert donor["name"] == "Integration Donor"
    assert donor["bloodGroup"] == "B+"
    assert donor["unitNumber"].startswith("UNIT-B+-")

    donors = client.get(f"{API}/donors")
    assert donors.status_code == 200
    stored_donor, = [row for row in donors.json() if row["id"] == donor["id"]]
    assert stored_donor["unitNumber"] == donor["unitNumber"]
    with database.connect() as connection:
        row = connection.execute(
            text(
                "SELECT d.status, i.status, i.quantity_ml FROM donations d "
                "JOIN blood_inventory i ON i.donation_id = d.id "
                "WHERE d.donor_id = :id AND i.unit_number = :unit"
            ),
            {"id": donor["id"], "unit": donor["unitNumber"]},
        ).one()
    assert tuple(row) == ("COMPLETED", "AVAILABLE", 450)


def test_underage_donor_is_rejected_and_registration_rolls_back(client, database):
    response = client.post(f"{API}/donors", json=donor_payload(database, age_days=10 * 365))
    assert response.status_code == 400
    assert "at least 18 years old" in response.json()["detail"]
    with database.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM donors")) == 2
        assert connection.scalar(text("SELECT COUNT(*) FROM users")) == 5


def test_delete_donor_with_existing_donations_preserves_record(client):
    donors = client.get(f"{API}/donors")
    assert donors.status_code == 200
    donor, = [row for row in donors.json() if row["name"] == "John Doe"]
    response = client.delete(f"{API}/donors/{donor['id']}")
    assert response.status_code == 400
    after = client.get(f"{API}/donors")
    assert after.status_code == 200
    assert any(row["id"] == donor["id"] for row in after.json())


def test_approval_allocates_the_first_expiring_unit(client, database):
    with database.begin() as connection:
        connection.execute(
            text("UPDATE blood_inventory SET expiry_date = CURRENT_DATE + 2 WHERE unit_number = :unit"),
            {"unit": "UNIT-A+-2002"},
        )
    request = create_request(client, database, group="A+")

    response = client.patch(f"{API}/requests/{request['id']}/status", json={"status": "Approved"})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Approved"
    with database.connect() as connection:
        row = connection.execute(
            text(
                "SELECT i.unit_number, i.status FROM request_fulfillments f "
                "JOIN blood_inventory i ON i.id = f.inventory_id WHERE f.request_id = :id"
            ),
            {"id": request["id"]},
        ).one()
    assert tuple(row) == ("UNIT-A+-2002", "USED")


def test_insufficient_stock_leaves_request_pending_and_stock_unchanged(client, database):
    request = create_request(client, database, units=2)
    response = client.patch(f"{API}/requests/{request['id']}/status", json={"status": "Approved"})
    assert response.status_code == 400

    with database.connect() as connection:
        assert connection.scalar(
            text("SELECT status FROM blood_requests WHERE id = :id"), {"id": request["id"]}
        ) == "PENDING"
        assert connection.scalar(text("SELECT COUNT(*) FROM request_fulfillments")) == 0
        assert connection.scalar(
            text("SELECT status FROM blood_inventory WHERE unit_number = 'UNIT-O+-1001'")
        ) == "AVAILABLE"


def test_competing_approvals_allocate_the_last_unit_only_once(client, database):
    requests = [create_request(client, database) for _ in range(2)]
    start = Barrier(2)

    def approve(request):
        start.wait(timeout=10)
        return client.patch(f"{API}/requests/{request['id']}/status", json={"status": "Approved"})

    with ThreadPoolExecutor(max_workers=2) as workers:
        responses = list(workers.map(approve, requests))

    assert sorted(response.status_code for response in responses) == [200, 400]
    with database.connect() as connection:
        allocated_id, = connection.execute(text("SELECT request_id FROM request_fulfillments")).scalars()
        for request, response in zip(requests, responses):
            expected = "APPROVED" if response.status_code == 200 else "PENDING"
            assert connection.scalar(
                text("SELECT status FROM blood_requests WHERE id = :id"), {"id": request["id"]}
            ) == expected
            if expected == "APPROVED":
                assert allocated_id == request["id"]


@pytest.mark.parametrize(
    ("method", "path", "body", "message"),
    [
        ("PATCH", "/inventory/units/999999", {"status": "RESERVED"}, "Inventory unit not found"),
        ("DELETE", "/donors/999999", None, "Donor not found"),
        ("PATCH", "/requests/999999/status", {"status": "Approved"}, "Request not found"),
    ],
)
def test_missing_resources_return_404(client, method, path, body, message):
    response = client.request(method, f"{API}{path}", json=body)
    assert response.status_code == 404
    assert response.json()["detail"] == message
