import sqlite3
from datetime import datetime

from flask import current_app


def get_db_path():
    from pathlib import Path

    return Path(current_app.config["DATABASE_PATH"])


def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def list_installments(customer_id: int):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM installments
            WHERE customer_id = ?
            ORDER BY payment_date DESC, id DESC
            """,
            (customer_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_installment(customer_id: int, data: dict):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO installments (customer_id, amount, payment_date, note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                float(data["amount"]),
                data["payment_date"],
                (data.get("note") or "").strip(),
                now,
            ),
        )
        return cursor.lastrowid


def get_total_paid_for_customer(customer_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as total FROM installments WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
    return float(row["total"]) if row else 0.0
