"""Main Flask application for Smart Expense Tracker."""

from functools import wraps
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db import MySQLError, check_db_health, execute_write, query_all, query_one
from services import (
    calculate_budget_summary,
    parse_month_year,
    validate_budget_payload,
    validate_category_payload,
    validate_login,
    validate_registration,
    validate_transaction_payload,
)


def create_app(config_overrides=None):
    """Application factory creating and configuring the Flask app."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    def login_required_api(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return jsonify({"error": "Authentication required. Please log in."}), 401
            return view_func(*args, **kwargs)

        return wrapped

    def current_user_id():
        return session.get("user_id")

    @app.errorhandler(MySQLError)
    def handle_mysql_error(exc):
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": "Database connection error. Please verify MySQL is running and configured.",
                        "detail": str(exc),
                    }
                ),
                503,
            )
        return f"Database error: {exc}", 503

    # ------------------------------------------------------------------
    # Page routes
    # ------------------------------------------------------------------
    @app.get("/")
    def index():
        if current_user_id():
            return redirect(url_for("dashboard_page"))
        return redirect(url_for("login_page"))

    @app.get("/login")
    def login_page():
        if current_user_id():
            return redirect(url_for("dashboard_page"))
        return render_template("login.html")

    @app.get("/register")
    def register_page():
        if current_user_id():
            return redirect(url_for("dashboard_page"))
        return render_template("register.html")

    @app.get("/dashboard")
    def dashboard_page():
        if not current_user_id():
            return redirect(url_for("login_page"))
        return render_template("dashboard.html")

    # ------------------------------------------------------------------
    # Health route
    # ------------------------------------------------------------------
    @app.get("/api/health")
    def health():
        try:
            check_db_health()
            return jsonify({"status": "ok", "database": "connected"}), 200
        except MySQLError as exc:
            return jsonify({"status": "error", "database": "disconnected", "detail": str(exc)}), 503

    # ------------------------------------------------------------------
    # Authentication routes
    # ------------------------------------------------------------------
    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True) or {}
        cleaned, error = validate_registration(
            data.get("name"), data.get("email"), data.get("password")
        )
        if error:
            return jsonify({"error": error}), 400

        existing = query_one(
            "SELECT user_id FROM users WHERE email = %s", (cleaned["email"],)
        )
        if existing:
            return jsonify({"error": "An account with this email already exists."}), 409

        password_hash = generate_password_hash(cleaned["password"])
        user_id, _ = execute_write(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
            (cleaned["name"], cleaned["email"], password_hash),
        )

        session.clear()
        session["user_id"] = user_id
        session.permanent = True

        return (
            jsonify(
                {
                    "message": "Account created successfully.",
                    "user": {
                        "user_id": user_id,
                        "name": cleaned["name"],
                        "email": cleaned["email"],
                    },
                }
            ),
            201,
        )

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        cleaned, error = validate_login(data.get("email"), data.get("password"))
        if error:
            return jsonify({"error": error}), 400

        user = query_one(
            "SELECT user_id, name, email, password_hash FROM users WHERE email = %s",
            (cleaned["email"],),
        )
        if not user or not check_password_hash(user["password_hash"], cleaned["password"]):
            return jsonify({"error": "Invalid email or password."}), 401

        session.clear()
        session["user_id"] = user["user_id"]
        session.permanent = True

        return (
            jsonify(
                {
                    "message": "Logged in successfully.",
                    "user": {
                        "user_id": user["user_id"],
                        "name": user["name"],
                        "email": user["email"],
                    },
                }
            ),
            200,
        )

    @app.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify({"message": "Logged out successfully."}), 200

    @app.get("/api/auth/me")
    @login_required_api
    def auth_me():
        user = query_one(
            "SELECT user_id, name, email, created_at FROM users WHERE user_id = %s",
            (current_user_id(),),
        )
        if not user:
            session.clear()
            return jsonify({"error": "User account not found."}), 401
        return jsonify({"user": user}), 200

    # ------------------------------------------------------------------
    # Category routes
    # ------------------------------------------------------------------
    @app.get("/api/categories")
    @login_required_api
    def list_categories():
        cat_type = (request.args.get("type") or "").strip().lower()
        user_id = current_user_id()

        if cat_type:
            if cat_type not in ("income", "expense"):
                return jsonify({"error": "Category type must be 'income' or 'expense'."}), 400
            rows = query_all(
                """
                SELECT category_id, user_id, category_name, category_type
                FROM categories
                WHERE (user_id IS NULL OR user_id = %s) AND category_type = %s
                ORDER BY user_id IS NOT NULL, category_name ASC
                """,
                (user_id, cat_type),
            )
        else:
            rows = query_all(
                """
                SELECT category_id, user_id, category_name, category_type
                FROM categories
                WHERE user_id IS NULL OR user_id = %s
                ORDER BY category_type ASC, user_id IS NOT NULL, category_name ASC
                """,
                (user_id,),
            )

        return jsonify({"categories": rows}), 200

    @app.post("/api/categories")
    @login_required_api
    def create_category():
        data = request.get_json(silent=True) or {}
        cleaned, error = validate_category_payload(data)
        if error:
            return jsonify({"error": error}), 400

        user_id = current_user_id()
        existing = query_one(
            """
            SELECT category_id
            FROM categories
            WHERE (user_id IS NULL OR user_id = %s)
              AND LOWER(category_name) = LOWER(%s)
              AND category_type = %s
            """,
            (user_id, cleaned["category_name"], cleaned["category_type"]),
        )
        if existing:
            return jsonify({"error": "This category already exists."}), 409

        cat_id, _ = execute_write(
            "INSERT INTO categories (user_id, category_name, category_type) VALUES (%s, %s, %s)",
            (user_id, cleaned["category_name"], cleaned["category_type"]),
        )
        created = query_one(
            "SELECT category_id, user_id, category_name, category_type FROM categories WHERE category_id = %s",
            (cat_id,),
        )
        return jsonify({"message": "Category created.", "category": created}), 201

    # ------------------------------------------------------------------
    # Transaction routes
    # ------------------------------------------------------------------
    @app.get("/api/transactions")
    @login_required_api
    def list_transactions():
        user_id = current_user_id()
        month_arg = request.args.get("month")
        year_arg = request.args.get("year")
        tx_type = (request.args.get("type") or "").strip().lower()

        where_clauses = ["t.user_id = %s"]
        params = [user_id]

        if month_arg is not None or year_arg is not None:
            month, year, err = parse_month_year(month_arg, year_arg)
            if err:
                return jsonify({"error": err}), 400
            where_clauses.append("MONTH(t.transaction_date) = %s AND YEAR(t.transaction_date) = %s")
            params.extend([month, year])

        if tx_type:
            if tx_type not in ("income", "expense"):
                return jsonify({"error": "Type filter must be 'income' or 'expense'."}), 400
            where_clauses.append("t.transaction_type = %s")
            params.append(tx_type)

        sql = f"""
            SELECT
                t.transaction_id,
                t.user_id,
                t.category_id,
                c.category_name,
                t.transaction_type,
                t.amount,
                t.description,
                t.transaction_date,
                t.created_at
            FROM transactions t
            INNER JOIN categories c ON t.category_id = c.category_id
            WHERE {' AND '.join(where_clauses)}
            ORDER BY t.transaction_date DESC, t.transaction_id DESC
        """
        rows = query_all(sql, tuple(params))
        return jsonify({"transactions": rows}), 200

    @app.post("/api/transactions")
    @login_required_api
    def create_transaction():
        data = request.get_json(silent=True) or {}
        cleaned, error = validate_transaction_payload(data)
        if error:
            return jsonify({"error": error}), 400

        user_id = current_user_id()
        category = query_one(
            """
            SELECT category_id, category_type
            FROM categories
            WHERE category_id = %s AND (user_id IS NULL OR user_id = %s)
            """,
            (cleaned["category_id"], user_id),
        )
        if not category:
            return jsonify({"error": "Selected category does not exist."}), 400
        if category["category_type"] != cleaned["transaction_type"]:
            return (
                jsonify(
                    {
                        "error": f"Selected category is for {category['category_type']}, not {cleaned['transaction_type']}."
                    }
                ),
                400,
            )

        tx_id, _ = execute_write(
            """
            INSERT INTO transactions (user_id, category_id, transaction_type, amount, description, transaction_date)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                cleaned["category_id"],
                cleaned["transaction_type"],
                cleaned["amount"],
                cleaned["description"],
                cleaned["transaction_date"],
            ),
        )

        created = query_one(
            """
            SELECT
                t.transaction_id, t.user_id, t.category_id, c.category_name,
                t.transaction_type, t.amount, t.description, t.transaction_date, t.created_at
            FROM transactions t
            INNER JOIN categories c ON t.category_id = c.category_id
            WHERE t.transaction_id = %s AND t.user_id = %s
            """,
            (tx_id, user_id),
        )
        return jsonify({"message": "Transaction saved.", "transaction": created}), 201

    @app.put("/api/transactions/<int:transaction_id>")
    @login_required_api
    def update_transaction(transaction_id):
        data = request.get_json(silent=True) or {}
        cleaned, error = validate_transaction_payload(data)
        if error:
            return jsonify({"error": error}), 400

        user_id = current_user_id()
        existing = query_one(
            "SELECT transaction_id FROM transactions WHERE transaction_id = %s AND user_id = %s",
            (transaction_id, user_id),
        )
        if not existing:
            return jsonify({"error": "Transaction not found."}), 404

        category = query_one(
            """
            SELECT category_id, category_type
            FROM categories
            WHERE category_id = %s AND (user_id IS NULL OR user_id = %s)
            """,
            (cleaned["category_id"], user_id),
        )
        if not category:
            return jsonify({"error": "Selected category does not exist."}), 400
        if category["category_type"] != cleaned["transaction_type"]:
            return (
                jsonify(
                    {
                        "error": f"Selected category is for {category['category_type']}, not {cleaned['transaction_type']}."
                    }
                ),
                400,
            )

        execute_write(
            """
            UPDATE transactions
            SET category_id = %s,
                transaction_type = %s,
                amount = %s,
                description = %s,
                transaction_date = %s
            WHERE transaction_id = %s AND user_id = %s
            """,
            (
                cleaned["category_id"],
                cleaned["transaction_type"],
                cleaned["amount"],
                cleaned["description"],
                cleaned["transaction_date"],
                transaction_id,
                user_id,
            ),
        )

        updated = query_one(
            """
            SELECT
                t.transaction_id, t.user_id, t.category_id, c.category_name,
                t.transaction_type, t.amount, t.description, t.transaction_date, t.created_at
            FROM transactions t
            INNER JOIN categories c ON t.category_id = c.category_id
            WHERE t.transaction_id = %s AND t.user_id = %s
            """,
            (transaction_id, user_id),
        )
        return jsonify({"message": "Transaction updated.", "transaction": updated}), 200

    @app.delete("/api/transactions/<int:transaction_id>")
    @login_required_api
    def delete_transaction(transaction_id):
        user_id = current_user_id()
        _, rowcount = execute_write(
            "DELETE FROM transactions WHERE transaction_id = %s AND user_id = %s",
            (transaction_id, user_id),
        )
        if rowcount == 0:
            return jsonify({"error": "Transaction not found."}), 404
        return jsonify({"message": "Transaction deleted."}), 200

    # ------------------------------------------------------------------
    # Monthly Budget routes
    # ------------------------------------------------------------------
    def fetch_budget_summary(user_id, month, year):
        budget_row = query_one(
            """
            SELECT budget_id, budget_amount
            FROM budgets
            WHERE user_id = %s AND month = %s AND year = %s
            """,
            (user_id, month, year),
        )
        expense_row = query_one(
            """
            SELECT COALESCE(SUM(amount), 0) AS monthly_expenses
            FROM transactions
            WHERE user_id = %s
              AND transaction_type = 'expense'
              AND MONTH(transaction_date) = %s
              AND YEAR(transaction_date) = %s
            """,
            (user_id, month, year),
        )
        budget_amount = budget_row["budget_amount"] if budget_row else None
        monthly_expenses = expense_row["monthly_expenses"] if expense_row else 0.0
        summary = calculate_budget_summary(
            budget_amount,
            monthly_expenses,
            warning_threshold=app.config["BUDGET_WARNING_THRESHOLD"],
        )
        summary["month"] = month
        summary["year"] = year
        return summary

    @app.get("/api/budgets")
    @login_required_api
    def get_budget():
        month, year, err = parse_month_year(
            request.args.get("month"), request.args.get("year")
        )
        if err:
            return jsonify({"error": err}), 400
        summary = fetch_budget_summary(current_user_id(), month, year)
        return jsonify({"budget": summary}), 200

    @app.route("/api/budgets", methods=["POST", "PUT"])
    @login_required_api
    def upsert_budget():
        data = request.get_json(silent=True) or {}
        cleaned, error = validate_budget_payload(data)
        if error:
            return jsonify({"error": error}), 400

        user_id = current_user_id()
        execute_write(
            """
            INSERT INTO budgets (user_id, month, year, budget_amount)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE budget_amount = VALUES(budget_amount)
            """,
            (user_id, cleaned["month"], cleaned["year"], cleaned["budget_amount"]),
        )
        summary = fetch_budget_summary(user_id, cleaned["month"], cleaned["year"])
        return jsonify({"message": "Monthly budget saved.", "budget": summary}), 200

    # ------------------------------------------------------------------
    # Analytics & Summary route
    # ------------------------------------------------------------------
    @app.get("/api/analytics/summary")
    @login_required_api
    def analytics_summary():
        month, year, err = parse_month_year(
            request.args.get("month"), request.args.get("year")
        )
        if err:
            return jsonify({"error": err}), 400

        user_id = current_user_id()

        totals_row = query_one(
            """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type = 'income' THEN amount ELSE 0 END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN transaction_type = 'expense' THEN amount ELSE 0 END), 0) AS total_expenses
            FROM transactions
            WHERE user_id = %s
              AND MONTH(transaction_date) = %s
              AND YEAR(transaction_date) = %s
            """,
            (user_id, month, year),
        )
        total_income = round(float(totals_row["total_income"]), 2)
        total_expenses = round(float(totals_row["total_expenses"]), 2)
        net_balance = round(total_income - total_expenses, 2)

        budget_summary = fetch_budget_summary(user_id, month, year)

        category_rows = query_all(
            """
            SELECT
                c.category_id,
                c.category_name,
                COALESCE(SUM(t.amount), 0) AS total_amount,
                COUNT(t.transaction_id) AS transaction_count
            FROM transactions t
            INNER JOIN categories c ON t.category_id = c.category_id
            WHERE t.user_id = %s
              AND t.transaction_type = 'expense'
              AND MONTH(t.transaction_date) = %s
              AND YEAR(t.transaction_date) = %s
            GROUP BY c.category_id, c.category_name
            ORDER BY total_amount DESC, c.category_name ASC
            """,
            (user_id, month, year),
        )

        monthly_rows = query_all(
            """
            SELECT
                MONTH(transaction_date) AS month_num,
                COALESCE(SUM(CASE WHEN transaction_type = 'income' THEN amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN transaction_type = 'expense' THEN amount ELSE 0 END), 0) AS expenses
            FROM transactions
            WHERE user_id = %s AND YEAR(transaction_date) = %s
            GROUP BY MONTH(transaction_date)
            ORDER BY month_num ASC
            """,
            (user_id, year),
        )

        month_map = {row["month_num"]: row for row in monthly_rows}
        month_names = [
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        ]
        monthly_trend = []
        for idx in range(1, 13):
            item = month_map.get(idx)
            monthly_trend.append(
                {
                    "month": idx,
                    "label": month_names[idx - 1],
                    "income": round(float(item["income"]), 2) if item else 0.0,
                    "expenses": round(float(item["expenses"]), 2) if item else 0.0,
                }
            )

        return (
            jsonify(
                {
                    "month": month,
                    "year": year,
                    "total_income": total_income,
                    "total_expenses": total_expenses,
                    "net_balance": net_balance,
                    "budget": budget_summary,
                    "category_breakdown": category_rows,
                    "monthly_trend": monthly_trend,
                }
            ),
            200,
        )

    return app


app = create_app()

if __name__ == "__main__":
    import os

    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=True)
