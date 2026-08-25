import sqlite3
import tempfile
from pathlib import Path

from app import create_app


def build_app(tmp_path: Path):
    db_path = tmp_path / "test_app.db"
    app = create_app({"TESTING": True, "DATABASE_PATH": str(db_path)})
    return app


def test_customer_creation_and_installment_flow():
    with tempfile.TemporaryDirectory() as tmpdir:
        app = build_app(Path(tmpdir))
        client = app.test_client()

        response = client.post(
            "/customers/new",
            data={
                "name": "أحمد محمد",
                "device_type": "هاتف",
                "device_price": "2500",
                "down_payment": "500",
                "installment_count": "12",
                "installment_value": "200",
                "purchase_date": "2026-08-01",
            },
            follow_redirects=False,
        )

        assert response.status_code == 302

        with sqlite3.connect(Path(tmpdir) / "test_app.db") as conn:
            customer = conn.execute("SELECT * FROM customers").fetchone()
            assert customer is not None
            assert customer[1] == "أحمد محمد"

        response = client.post(
            "/customers/1/installments/new",
            data={
                "amount": "150",
                "payment_date": "2026-09-01",
                "note": "دفعة شهرية",
            },
            follow_redirects=False,
        )

        assert response.status_code == 302

        response = client.get("/customers/1")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "إجمالي المدفوع" in html
        assert "650.00" in html or "650.00" in html
        assert "الملاحظ" in html or "الملاحظة" in html


def test_invalid_customer_is_rejected():
    with tempfile.TemporaryDirectory() as tmpdir:
        app = build_app(Path(tmpdir))
        client = app.test_client()

        response = client.post(
            "/customers/new",
            data={
                "name": "",
                "device_type": "",
                "device_price": "-10",
                "down_payment": "1000",
                "installment_count": "x",
                "installment_value": "-5",
                "purchase_date": "",
            },
        )

        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "الاسم مطلوب" in html or "نوع الجهاز مطلوب" in html


def test_dashboard_summary_page():
    with tempfile.TemporaryDirectory() as tmpdir:
        app = build_app(Path(tmpdir))
        client = app.test_client()

        client.post(
            "/customers/new",
            data={
                "name": "عميل 1",
                "device_type": "هاتف",
                "device_price": "3000",
                "down_payment": "500",
                "installment_count": "10",
                "installment_value": "250",
                "purchase_date": "2026-08-01",
            },
        )

        client.post(
            "/customers/1/installments/new",
            data={
                "amount": "200",
                "payment_date": "2026-09-01",
                "note": "دفعة",
            },
        )

        response = client.get("/dashboard")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "لوحة الإحصائيات" in html
        assert "عدد العملاء" in html
        assert "إجمالي سعر المنتجات" in html
        assert "إجمالي الباقي للأجهزة" in html
        assert "إجمالي الأقساط المستلمة" not in html
        assert "إجمالي المقدم" not in html


def test_customer_search_autocomplete():
    with tempfile.TemporaryDirectory() as tmpdir:
        app = build_app(Path(tmpdir))
        client = app.test_client()

        client.post(
            "/customers/new",
            data={
                "name": "أحمد محمد",
                "device_type": "هاتف",
                "device_price": "2000",
                "down_payment": "400",
                "installment_count": "8",
                "installment_value": "200",
                "purchase_date": "2026-08-01",
            },
        )

        response = client.get("/customers/search?q=أح")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["results"]
        assert any(item["name"] == "أحمد محمد" for item in payload["results"]) 
