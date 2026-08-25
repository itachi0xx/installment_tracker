import sqlite3
from datetime import datetime
from pathlib import Path

from flask import current_app


def get_db_path() -> Path:
    return Path(current_app.config["DATABASE_PATH"])


def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database(db_path: str | Path | None = None):
    if db_path is not None:
        db_file = Path(db_path)
    else:
        db_file = get_db_path()

    db_file.parent.mkdir(parents=True, exist_ok=True)
    schema_path = Path(__file__).resolve().parent.parent / "database" / "schema.sql"
    with schema_path.open("r", encoding="utf-8") as schema_file:
        schema_sql = schema_file.read()

    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(schema_sql)


def list_customers(search: str = ""):
    query = """
        SELECT
            c.*,
            COALESCE(SUM(i.amount), 0) AS installment_total,
            (c.down_payment + COALESCE(SUM(i.amount), 0)) AS total_paid,
            MAX(0, c.device_price - (c.down_payment + COALESCE(SUM(i.amount), 0))) AS remaining
        FROM customers c
        LEFT JOIN installments i ON i.customer_id = c.id
    """
    params = []
    if search:
        query += " WHERE c.name LIKE ? "
        params.append(f"%{search}%")
    query += " GROUP BY c.id ORDER BY c.created_at DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_customer(customer_id: int):
    with get_connection() as conn:
        customer = conn.execute(
            "SELECT * FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()
        if customer is None:
            return None

        installment_total = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM installments WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()[0]

        customer_dict = dict(customer)
        customer_dict["total_paid"] = float(customer_dict["down_payment"]) + float(installment_total)
        customer_dict["remaining"] = max(float(customer_dict["device_price"]) - customer_dict["total_paid"], 0)
        return customer_dict


def create_customer(data: dict):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO customers (
                name, device_type, device_price, down_payment, installment_count,
                installment_value, purchase_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["name"].strip(),
                data["device_type"].strip(),
                float(data["device_price"]),
                float(data["down_payment"]),
                int(data["installment_count"]),
                float(data["installment_value"]),
                data["purchase_date"],
                now,
                now,
            ),
        )
        return cursor.lastrowid


def update_customer(customer_id: int, data: dict):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE customers
            SET name = ?, device_type = ?, device_price = ?, down_payment = ?,
                installment_count = ?, installment_value = ?, purchase_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                data["name"].strip(),
                data["device_type"].strip(),
                float(data["device_price"]),
                float(data["down_payment"]),
                int(data["installment_count"]),
                float(data["installment_value"]),
                data["purchase_date"],
                now,
                customer_id,
            ),
        )


def delete_customer(customer_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))


def get_customer_by_id(customer_id: int):
    return get_customer(customer_id)


def get_dashboard_stats():
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_customers,
                COALESCE(SUM(device_price), 0) AS total_device_price,
                COALESCE(SUM(down_payment), 0) AS total_down_payments,
                COALESCE((SELECT SUM(amount) FROM installments), 0) AS total_received_installments
            FROM customers
            """
        ).fetchone()

    stats = dict(row)
    stats["total_customers"] = int(stats.get("total_customers") or 0)
    stats["total_device_price"] = float(stats.get("total_device_price") or 0)
    stats["total_down_payments"] = float(stats.get("total_down_payments") or 0)
    stats["total_received_installments"] = float(stats.get("total_received_installments") or 0)
    return stats
