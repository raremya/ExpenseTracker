"""Initialize the MySQL database schema and optional sample demo data."""

import argparse
from datetime import date
from pathlib import Path
from werkzeug.security import generate_password_hash

from app import create_app
from db import execute_write, get_db_connection, query_one


def apply_schema(schema_path):
    """Execute all statements in schema.sql against the configured MySQL server."""
    sql_text = Path(schema_path).read_text(encoding="utf-8")
    conn = get_db_connection(include_database=False)
    cursor = conn.cursor()
    try:
        # Split on ';' at statement boundaries after stripping comment lines
        cleaned_lines = [
            line for line in sql_text.splitlines() if not line.strip().startswith("--")
        ]
        statements = [stmt.strip() for stmt in "\n".join(cleaned_lines).split(";") if stmt.strip()]
        for stmt in statements:
            cursor.execute(stmt)
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def seed_demo_data():
    """Insert a sample demo user, monthly budget, and transactions if not present."""
    demo_email = "demo@smartexpense.local"
    existing = query_one("SELECT user_id FROM users WHERE email = %s", (demo_email,))
    if existing:
        print(f"Demo user already exists ({demo_email}). Skipping seed.")
        return

    password_hash = generate_password_hash("demo1234")
    user_id, _ = execute_write(
        "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
        ("Alex Morgan", demo_email, password_hash),
    )

    today = date.today()
    month_start = today.replace(day=1)

    def get_cat_id(name, cat_type):
        row = query_one(
            "SELECT category_id FROM categories WHERE user_id IS NULL AND category_name = %s AND category_type = %s",
            (name, cat_type),
        )
        return row["category_id"]

    sample_rows = [
        ("income", get_cat_id("Salary", "income"), 3500.00, "Monthly Salary", month_start.replace(day=1).isoformat()),
        ("income", get_cat_id("Freelance", "income"), 450.00, "Website Design Project", month_start.replace(day=min(5, today.day)).isoformat()),
        ("expense", get_cat_id("Bills", "expense"), 950.00, "Apartment Rent & Utilities", month_start.replace(day=min(2, today.day)).isoformat()),
        ("expense", get_cat_id("Food", "expense"), 145.50, "Weekly Groceries", month_start.replace(day=min(4, today.day)).isoformat()),
        ("expense", get_cat_id("Travel", "expense"), 68.00, "Metro Pass & Fuel", month_start.replace(day=min(6, today.day)).isoformat()),
        ("expense", get_cat_id("Education", "expense"), 120.00, "Online Course Subscription", month_start.replace(day=min(8, today.day)).isoformat()),
        ("expense", get_cat_id("Shopping", "expense"), 89.99, "Headphones & Office Supplies", today.isoformat()),
    ]

    for tx_type, cat_id, amount, desc, tx_date in sample_rows:
        execute_write(
            """
            INSERT INTO transactions (user_id, category_id, transaction_type, amount, description, transaction_date)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (user_id, cat_id, tx_type, amount, desc, tx_date),
        )

    execute_write(
        """
        INSERT INTO budgets (user_id, month, year, budget_amount)
        VALUES (%s, %s, %s, %s)
        """,
        (user_id, today.month, today.year, 1800.00),
    )
    print(f"Seeded demo account: {demo_email} / demo1234")


def main():
    parser = argparse.ArgumentParser(description="Initialize Smart Expense Tracker MySQL database.")
    parser.add_argument("--seed", action="store_true", help="Insert demo user and sample transactions")
    args = parser.parse_args()

    app = create_app()
    schema_file = Path(__file__).resolve().parent / "schema.sql"
    with app.app_context():
        apply_schema(schema_file)
        print("Database schema applied successfully.")
        if args.seed:
            seed_demo_data()


if __name__ == "__main__":
    main()
