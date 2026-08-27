from __future__ import annotations

from typing import Any

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

from config import DATABASE_PATH, SECRET_KEY
from services.customer_service import (
    create_customer,
    delete_customer,
    get_customer,
    get_dashboard_stats,
    initialize_database,
    list_customers,
    update_customer,
)
from services.instalment_service import create_installment, list_installments


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__)
    app.config["DATABASE_PATH"] = str(DATABASE_PATH)
    app.config["SECRET_KEY"] = SECRET_KEY

    if test_config:
        app.config.update(test_config)

    initialize_database(app.config["DATABASE_PATH"])

    def customer_form_errors(form_data: dict[str, Any]) -> dict[str, str]:
        errors: dict[str, str] = {}

        name = (form_data.get("name") or "").strip()
        if not name:
            errors["name"] = "الاسم مطلوب."

        device_type = (form_data.get("device_type") or "").strip()
        if not device_type:
            errors["device_type"] = "نوع الجهاز مطلوب."

        try:
            device_price = float(form_data.get("device_price") or 0)
        except (TypeError, ValueError):
            errors["device_price"] = "سعر الجهاز غير صحيح."
            device_price = 0.0
        if device_price < 0:
            errors["device_price"] = "سعر الجهاز لا يمكن أن يكون سالبًا."

        try:
            down_payment = float(form_data.get("down_payment") or 0)
        except (TypeError, ValueError):
            errors["down_payment"] = "المقدم غير صحيح."
            down_payment = 0.0
        if down_payment < 0:
            errors["down_payment"] = "المقدم لا يمكن أن يكون سالبًا."
        if down_payment > device_price:
            errors["down_payment"] = "المقدم لا يمكن أن يكون أكبر من سعر الجهاز."

        installment_count_raw = (form_data.get("installment_count") or "").strip()
        if not installment_count_raw:
            errors["installment_count"] = "عدد الأقساط مطلوب."
        else:
            try:
                installment_count = int(installment_count_raw)
                if installment_count < 0:
                    errors["installment_count"] = "عدد الأقساط لا يمكن أن يكون سالبًا."
            except ValueError:
                errors["installment_count"] = "عدد الأقساط غير صحيح."

        try:
            installment_value = float(form_data.get("installment_value") or 0)
        except (TypeError, ValueError):
            errors["installment_value"] = "قيمة القسط غير صحيحة."
            installment_value = 0.0
        if installment_value < 0:
            errors["installment_value"] = "قيمة القسط لا يمكن أن تكون سالبة."

        purchase_date = (form_data.get("purchase_date") or "").strip()
        if not purchase_date:
            errors["purchase_date"] = "تاريخ الشراء مطلوب."

        return errors

    def installment_form_errors(form_data: dict[str, Any], customer: dict[str, Any]) -> dict[str, str]:
        errors: dict[str, str] = {}
        try:
            amount = float(form_data.get("amount") or 0)
        except (TypeError, ValueError):
            errors["amount"] = "مبلغ القسط غير صحيح."
            amount = 0.0

        if amount <= 0:
            errors["amount"] = "مبلغ القسط يجب أن يكون أكبر من صفر."

        payment_date = (form_data.get("payment_date") or "").strip()
        if not payment_date:
            errors["payment_date"] = "تاريخ الدفع مطلوب."

        remaining_balance = float(customer["remaining"])
        if amount > remaining_balance:
            errors["amount"] = "مبلغ القسط لا يمكن أن يتجاوز الرصيد المتبقي."

        return errors

    @app.route("/")
    def customers_index():
        search = (request.args.get("search") or "").strip()
        customers = list_customers(search)
        return render_template("customers.html", customers=customers, search=search)

    @app.route("/dashboard")
    def dashboard():
        stats = get_dashboard_stats()
        return render_template("dashboard.html", stats=stats)

    @app.route("/customers/search")
    def search_customers():
        query = (request.args.get("q") or "").strip()
        if not query:
            return jsonify({"results": []})

        matched = list_customers(query)[:10]
        return jsonify({
            "results": [
                {
                    "id": customer["id"],
                    "name": customer["name"],
                    "url": url_for("customer_details", customer_id=customer["id"]),
                }
                for customer in matched
            ]
        })

    @app.route("/customers/new", methods=["GET", "POST"])
    def add_customer():
        if request.method == "POST":
            form_data = request.form.to_dict()
            errors = customer_form_errors(form_data)
            if errors:
                return render_template(
                    "customer_form.html",
                    form_data=form_data,
                    errors=errors,
                    mode="new",
                )

            # compute installment_value server-side to ensure consistency
            try:
                price = float(form_data.get("device_price") or 0)
                down = float(form_data.get("down_payment") or 0)
                count = int(form_data.get("installment_count") or 0)
                if count > 0:
                    form_data["installment_value"] = f"{max(price - down, 0)/count:.2f}"
                else:
                    form_data["installment_value"] = "0.00"
            except Exception:
                form_data["installment_value"] = form_data.get("installment_value") or "0.00"

            customer_id = create_customer(form_data)
            flash("تمت إضافة العميل بنجاح.", "success")
            return redirect(url_for("customer_details", customer_id=customer_id))

        return render_template("customer_form.html", form_data={}, errors={}, mode="new")

    @app.route("/customers/<int:customer_id>")
    def customer_details(customer_id: int):
        customer = get_customer(customer_id)
        if customer is None:
            abort(404)

        installments = list_installments(customer_id)
        return render_template(
            "customer_details.html",
            customer=customer,
            installments=installments,
        )

    @app.route("/customers/<int:customer_id>/edit", methods=["GET", "POST"])
    def edit_customer(customer_id: int):
        customer = get_customer(customer_id)
        if customer is None:
            abort(404)

        if request.method == "POST":
            form_data = request.form.to_dict()
            errors = customer_form_errors(form_data)
            if errors:
                return render_template(
                    "customer_form.html",
                    form_data=form_data,
                    errors=errors,
                    mode="edit",
                    customer=customer,
                )

            # compute installment_value on the server as well
            try:
                price = float(form_data.get("device_price") or 0)
                down = float(form_data.get("down_payment") or 0)
                count = int(form_data.get("installment_count") or 0)
                if count > 0:
                    form_data["installment_value"] = f"{max(price - down, 0)/count:.2f}"
                else:
                    form_data["installment_value"] = "0.00"
            except Exception:
                form_data["installment_value"] = form_data.get("installment_value") or "0.00"

            update_customer(customer_id, form_data)
            flash("تم تحديث بيانات العميل بنجاح.", "success")
            return redirect(url_for("customer_details", customer_id=customer_id))

        return render_template(
            "customer_form.html",
            form_data=customer,
            errors={},
            mode="edit",
            customer=customer,
        )

    @app.route("/customers/<int:customer_id>/delete", methods=["POST"])
    def delete_customer_route(customer_id: int):
        customer = get_customer(customer_id)
        if customer is None:
            abort(404)

        delete_customer(customer_id)
        flash("تم حذف العميل بنجاح.", "success")
        return redirect(url_for("customers_index"))

    @app.route("/customers/<int:customer_id>/installments/new", methods=["GET", "POST"])
    def add_installment(customer_id: int):
        customer = get_customer(customer_id)
        if customer is None:
            abort(404)

        if request.method == "POST":
            form_data = request.form.to_dict()
            errors = installment_form_errors(form_data, customer)
            if errors:
                return render_template(
                    "installment_form.html",
                    customer=customer,
                    form_data=form_data,
                    errors=errors,
                )

            create_installment(customer_id, form_data)
            flash("تم تسجيل القسط بنجاح.", "success")
            return redirect(url_for("customer_details", customer_id=customer_id))

        return render_template(
            "installment_form.html",
            customer=customer,
            form_data={},
            errors={},
        )

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
