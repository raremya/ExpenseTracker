"""Full-stack integration tests against the MySQL database."""

import sys
import uuid
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from db import MySQLError, check_db_health, execute_write, query_one


@pytest.fixture(scope="module")
def app_instance():
    app = create_app({"TESTING": True})
    with app.app_context():
        try:
            check_db_health()
        except MySQLError as exc:
            pytest.skip(f"MySQL database not reachable in this environment: {exc}")
    return app


def _register_and_login(client, name, password="Password123!"):
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201
    return email, resp.get_json()["user"]["user_id"]


def _cleanup_user(app, user_id):
    with app.app_context():
        execute_write("DELETE FROM users WHERE user_id = %s", (user_id,))


def test_auth_security_and_password_hashing(app_instance):
    client = app_instance.test_client()

    # Unauthenticated private route is blocked
    unauth = client.get("/api/transactions")
    assert unauth.status_code == 401

    email, user_id = _register_and_login(client, "User Security", "MySecret99")
    try:
        # Password must be hashed in MySQL (never plain text)
        with app_instance.app_context():
            row = query_one("SELECT password_hash FROM users WHERE user_id = %s", (user_id,))
        assert row["password_hash"] != "MySecret99"
        assert len(row["password_hash"]) > 30

        # Duplicate email rejected
        dup = client.post(
            "/api/auth/register",
            json={"name": "Dup", "email": email, "password": "Password123!"},
        )
        assert dup.status_code == 409

        # Logout clears session
        assert client.post("/api/auth/logout").status_code == 200
        assert client.get("/api/auth/me").status_code == 401

        # Wrong password rejected without revealing email existence
        bad_login = client.post(
            "/api/auth/login",
            json={"email": email, "password": "WrongPassword"},
        )
        assert bad_login.status_code == 401
        assert bad_login.get_json()["error"] == "Invalid email or password."
    finally:
        _cleanup_user(app_instance, user_id)


def test_transactions_budgets_analytics_and_user_isolation(app_instance):
    client_a = app_instance.test_client()
    client_b = app_instance.test_client()

    _, user_a_id = _register_and_login(client_a, "User A")
    _, user_b_id = _register_and_login(client_b, "User B")

    try:
        cats_res = client_a.get("/api/categories")
        assert cats_res.status_code == 200
        cats = cats_res.get_json()["categories"]
        expense_cat = next(c for c in cats if c["category_type"] == "expense")
        income_cat = next(c for c in cats if c["category_type"] == "income")

        # 1. Invalid zero / negative amounts rejected
        assert (
            client_a.post(
                "/api/transactions",
                json={
                    "transaction_type": "expense",
                    "category_id": expense_cat["category_id"],
                    "amount": 0,
                    "transaction_date": "2026-12-10",
                },
            ).status_code
            == 400
        )

        # 2. Add income transaction -> income rises, expenses remain 0
        inc_res = client_a.post(
            "/api/transactions",
            json={
                "transaction_type": "income",
                "category_id": income_cat["category_id"],
                "amount": 2000.00,
                "transaction_date": "2026-12-01",
                "description": "Monthly Salary",
            },
        )
        assert inc_res.status_code == 201

        # 3. SQL injection string is stored safely as plain text
        sql_payload = "Lunch'; DROP TABLE transactions; --"
        exp_res = client_a.post(
            "/api/transactions",
            json={
                "transaction_type": "expense",
                "category_id": expense_cat["category_id"],
                "amount": 850.00,
                "transaction_date": "2026-12-05",
                "description": sql_payload,
            },
        )
        assert exp_res.status_code == 201
        tx_a_id = exp_res.get_json()["transaction"]["transaction_id"]
        assert exp_res.get_json()["transaction"]["description"] == sql_payload

        # 4. Different month transaction does NOT affect Dec 2026 totals
        other_month = client_a.post(
            "/api/transactions",
            json={
                "transaction_type": "expense",
                "category_id": expense_cat["category_id"],
                "amount": 500.00,
                "transaction_date": "2026-11-15",
                "description": "November expense",
            },
        )
        assert other_month.status_code == 201

        # 5. Set monthly budget = 1000 -> 850 spent => 85% warning
        bud_res = client_a.post(
            "/api/budgets",
            json={"month": 12, "year": 2026, "budget_amount": 1000.00},
        )
        assert bud_res.status_code == 200
        assert bud_res.get_json()["budget"]["status"] == "warning"
        assert bud_res.get_json()["budget"]["remaining_budget"] == 150.0

        # 6. Exceed budget by adding 300 expense -> total expenses 1150 -> exceeded
        exp2_res = client_a.post(
            "/api/transactions",
            json={
                "transaction_type": "expense",
                "category_id": expense_cat["category_id"],
                "amount": 300.00,
                "transaction_date": "2026-12-12",
                "description": "Extra purchase",
            },
        )
        assert exp2_res.status_code == 201
        tx_a2_id = exp2_res.get_json()["transaction"]["transaction_id"]

        summary_res = client_a.get("/api/analytics/summary?month=12&year=2026")
        assert summary_res.status_code == 200
        summary = summary_res.get_json()
        assert summary["total_income"] == 2000.0
        assert summary["total_expenses"] == 1150.0
        assert summary["net_balance"] == 850.0
        assert summary["budget"]["status"] == "exceeded"
        assert summary["budget"]["remaining_budget"] == -150.0
        # Category breakdown excludes income
        assert sum(item["total_amount"] for item in summary["category_breakdown"]) == 1150.0

        # 7. User B cannot view, edit, or delete User A's transactions
        b_list = client_b.get("/api/transactions?month=12&year=2026").get_json()["transactions"]
        assert b_list == []
        assert (
            client_b.put(
                f"/api/transactions/{tx_a_id}",
                json={
                    "transaction_type": "expense",
                    "category_id": expense_cat["category_id"],
                    "amount": 10.00,
                    "transaction_date": "2026-12-05",
                    "description": "Hijack attempt",
                },
            ).status_code
            == 404
        )
        assert client_b.delete(f"/api/transactions/{tx_a_id}").status_code == 404

        # 8. User A deletes second transaction -> totals refresh back to 850
        assert client_a.delete(f"/api/transactions/{tx_a2_id}").status_code == 200
        refreshed = client_a.get("/api/analytics/summary?month=12&year=2026").get_json()
        assert refreshed["total_expenses"] == 850.0
        assert refreshed["budget"]["status"] == "warning"
    finally:
        _cleanup_user(app_instance, user_a_id)
        _cleanup_user(app_instance, user_b_id)
