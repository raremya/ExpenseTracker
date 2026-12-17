"""Validation and business logic helpers for Smart Expense Tracker."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
VALID_TYPES = ("income", "expense")


def validate_registration(name, email, password):
    """Validate registration fields and return (cleaned_data, error_message)."""
    clean_name = (name or "").strip()
    clean_email = (email or "").strip().lower()
    raw_password = password or ""

    if not clean_name:
        return None, "Name is required."
    if len(clean_name) > 100:
        return None, "Name must be 100 characters or fewer."
    if not clean_email or not EMAIL_PATTERN.match(clean_email):
        return None, "Please enter a valid email address."
    if len(clean_email) > 255:
        return None, "Email must be 255 characters or fewer."
    if len(raw_password) < 6:
        return None, "Password must be at least 6 characters long."

    return {
        "name": clean_name,
        "email": clean_email,
        "password": raw_password,
    }, None


def validate_login(email, password):
    """Validate login input presence and return (cleaned_data, error_message)."""
    clean_email = (email or "").strip().lower()
    raw_password = password or ""

    if not clean_email or not raw_password:
        return None, "Email and password are required."

    return {"email": clean_email, "password": raw_password}, None


def validate_category_payload(data):
    """Validate custom category creation payload."""
    name = (data.get("category_name") or "").strip()
    cat_type = (data.get("category_type") or "").strip().lower()

    if not name:
        return None, "Category name is required."
    if len(name) > 100:
        return None, "Category name must be 100 characters or fewer."
    if cat_type not in VALID_TYPES:
        return None, "Category type must be 'income' or 'expense'."

    return {"category_name": name, "category_type": cat_type}, None


def validate_transaction_payload(data):
    """Validate transaction creation/update fields."""
    tx_type = (data.get("transaction_type") or "").strip().lower()
    if tx_type not in VALID_TYPES:
        return None, "Transaction type must be 'income' or 'expense'."

    try:
        category_id = int(data.get("category_id"))
        if category_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, "Please choose a valid category."

    raw_amount = data.get("amount")
    try:
        amount = Decimal(str(raw_amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None, "Amount must be a valid number."
    if amount <= Decimal("0.00"):
        return None, "Amount must be greater than zero."
    if amount > Decimal("9999999999.99"):
        return None, "Amount exceeds the maximum allowed limit."

    raw_date = (data.get("transaction_date") or "").strip()
    try:
        parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        return None, "Transaction date must be in YYYY-MM-DD format."

    description = (data.get("description") or "").strip()
    if len(description) > 255:
        return None, "Description must be 255 characters or fewer."

    return {
        "transaction_type": tx_type,
        "category_id": category_id,
        "amount": amount,
        "description": description,
        "transaction_date": parsed_date.isoformat(),
    }, None


def validate_budget_payload(data):
    """Validate monthly budget creation/update fields."""
    try:
        month = int(data.get("month"))
        year = int(data.get("year"))
    except (TypeError, ValueError):
        return None, "Month and year must be valid numbers."

    if month < 1 or month > 12:
        return None, "Month must be between 1 and 12."
    if year < 2000 or year > 2100:
        return None, "Year must be between 2000 and 2100."

    try:
        budget_amount = Decimal(str(data.get("budget_amount"))).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None, "Budget amount must be a valid number."

    if budget_amount < Decimal("0.00"):
        return None, "Budget amount cannot be negative."
    if budget_amount > Decimal("9999999999.99"):
        return None, "Budget amount exceeds the maximum allowed limit."

    return {
        "month": month,
        "year": year,
        "budget_amount": budget_amount,
    }, None


def parse_month_year(month_arg=None, year_arg=None):
    """Parse ?month=YYYY-MM or ?month=M&year=Y, defaulting to today's month/year."""
    today = date.today()

    if month_arg and "-" in str(month_arg) and not year_arg:
        parts = str(month_arg).split("-", 1)
        try:
            year = int(parts[0])
            month = int(parts[1])
            if 1 <= month <= 12 and 2000 <= year <= 2100:
                return month, year, None
        except ValueError:
            pass
        return None, None, "Invalid month format. Expected YYYY-MM."

    if month_arg is None and year_arg is None:
        return today.month, today.year, None

    try:
        month = int(month_arg) if month_arg is not None else today.month
        year = int(year_arg) if year_arg is not None else today.year
    except (TypeError, ValueError):
        return None, None, "Month and year must be integers."

    if month < 1 or month > 12:
        return None, None, "Month must be between 1 and 12."
    if year < 2000 or year > 2100:
        return None, None, "Year must be between 2000 and 2100."

    return month, year, None


def calculate_budget_summary(budget_amount, monthly_expenses, warning_threshold=80.0):
    """Calculate remaining budget, usage percentage, and threshold status."""
    expenses_val = round(float(monthly_expenses or 0.0), 2)

    if budget_amount is None:
        return {
            "has_budget": False,
            "budget_amount": 0.0,
            "monthly_expenses": expenses_val,
            "remaining_budget": None,
            "usage_percentage": 0.0,
            "status": "no_budget",
            "warning_threshold": warning_threshold,
        }

    budget_val = round(float(budget_amount), 2)
    remaining = round(budget_val - expenses_val, 2)

    if budget_val == 0.0:
        usage_pct = 100.0 if expenses_val > 0.0 else 0.0
        status = "exceeded" if expenses_val > 0.0 else "on_track"
    else:
        usage_pct = round((expenses_val / budget_val) * 100.0, 1)
        if expenses_val > budget_val:
            status = "exceeded"
        elif usage_pct >= warning_threshold:
            status = "warning"
        else:
            status = "on_track"

    return {
        "has_budget": True,
        "budget_amount": budget_val,
        "monthly_expenses": expenses_val,
        "remaining_budget": remaining,
        "usage_percentage": usage_pct,
        "status": status,
        "warning_threshold": warning_threshold,
    }
