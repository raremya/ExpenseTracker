"""Unit tests for validation rules and budget calculation logic."""

from decimal import Decimal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import (
    calculate_budget_summary,
    parse_month_year,
    validate_budget_payload,
    validate_registration,
    validate_transaction_payload,
)


def test_registration_validation():
    _, err = validate_registration("", "a@b.com", "secret123")
    assert err == "Name is required."

    _, err = validate_registration("Alex", "not-an-email", "secret123")
    assert err == "Please enter a valid email address."

    _, err = validate_registration("Alex", "alex@example.com", "12345")
    assert err == "Password must be at least 6 characters long."

    cleaned, err = validate_registration("  Alex  ", "ALEX@Example.com", "secret123")
    assert err is None
    assert cleaned["name"] == "Alex"
    assert cleaned["email"] == "alex@example.com"


def test_transaction_validation_rejects_zero_and_negative():
    _, err_zero = validate_transaction_payload(
        {
            "transaction_type": "expense",
            "category_id": 1,
            "amount": 0,
            "transaction_date": "2026-12-17",
            "description": "Zero item",
        }
    )
    assert err_zero == "Amount must be greater than zero."

    _, err_neg = validate_transaction_payload(
        {
            "transaction_type": "expense",
            "category_id": 1,
            "amount": -25.50,
            "transaction_date": "2026-12-17",
            "description": "Negative item",
        }
    )
    assert err_neg == "Amount must be greater than zero."

    cleaned, err_ok = validate_transaction_payload(
        {
            "transaction_type": "income",
            "category_id": 9,
            "amount": "1250.5",
            "transaction_date": "2026-12-17",
            "description": "Salary",
        }
    )
    assert err_ok is None
    assert cleaned["amount"] == Decimal("1250.50")


def test_budget_validation_and_calculations():
    _, err = validate_budget_payload({"month": 13, "year": 2026, "budget_amount": 500})
    assert err == "Month must be between 1 and 12."

    # No budget set
    no_budget = calculate_budget_summary(None, 120.0)
    assert no_budget["has_budget"] is False
    assert no_budget["status"] == "no_budget"
    assert no_budget["remaining_budget"] is None

    # On track (< 80%)
    on_track = calculate_budget_summary(1000.0, 500.0)
    assert on_track["remaining_budget"] == 500.0
    assert on_track["usage_percentage"] == 50.0
    assert on_track["status"] == "on_track"

    # Warning threshold (>= 80% and <= 100%)
    warning = calculate_budget_summary(1000.0, 850.0)
    assert warning["remaining_budget"] == 150.0
    assert warning["usage_percentage"] == 85.0
    assert warning["status"] == "warning"

    # Exceeded (> 100%)
    exceeded = calculate_budget_summary(1000.0, 1125.0)
    assert exceeded["remaining_budget"] == -125.0
    assert exceeded["usage_percentage"] == 112.5
    assert exceeded["status"] == "exceeded"

    # Zero budget safety (no ZeroDivisionError)
    zero_clean = calculate_budget_summary(0.0, 0.0)
    assert zero_clean["usage_percentage"] == 0.0
    assert zero_clean["status"] == "on_track"

    zero_spent = calculate_budget_summary(0.0, 40.0)
    assert zero_spent["usage_percentage"] == 100.0
    assert zero_spent["status"] == "exceeded"


def test_parse_month_year():
    m, y, err = parse_month_year("2026-04", None)
    assert err is None
    assert (m, y) == (4, 2026)

    m2, y2, err2 = parse_month_year("12", "2026")
    assert err2 is None
    assert (m2, y2) == (12, 2026)
