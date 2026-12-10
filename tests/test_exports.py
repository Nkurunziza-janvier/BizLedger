"""PDF receipt, PDF report and Excel export smoke tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from app.reports.excel import export_report_excel
from app.reports.pdf import export_receipt_pdf, export_report_pdf


def _sale(context, product_id: int):
    return context.sales.create_sale(
        {
            "items": [{"product_id": product_id, "quantity": 2}],
            "payment_method": "Cash",
            "amount_paid": Decimal("4000"),
        }
    )


def test_exports_create_non_empty_files(context, make_product, tmp_path):
    product_id = make_product()
    sale = _sale(context, product_id)
    detail = context.sales.get_sale_detail(sale.id)
    profile = context.business.get_profile()

    receipt = export_receipt_pdf(profile, detail, tmp_path / "receipt.pdf")
    assert receipt.exists() and receipt.stat().st_size > 0

    today = date.today()
    report = context.reports.sales_report(today, today)
    pdf = export_report_pdf(report, profile, tmp_path / "sales.pdf")
    xlsx = export_report_excel(report, profile, tmp_path / "sales.xlsx")
    assert pdf.exists() and pdf.stat().st_size > 0
    assert xlsx.exists() and xlsx.stat().st_size > 0


def test_profit_report_exports_with_date_columns(context, make_product, tmp_path):
    product_id = make_product()
    _sale(context, product_id)
    context.expenses.create_expense(
        {"title": "Transport", "amount": Decimal("250"), "payment_method": "Cash"}
    )
    profile = context.business.get_profile()
    end = date.today()
    report = context.reports.profit_report(end - timedelta(days=2), end)

    pdf = export_report_pdf(report, profile, tmp_path / "profit.pdf")
    xlsx = export_report_excel(report, profile, tmp_path / "profit.xlsx")
    assert pdf.stat().st_size > 0
    assert xlsx.stat().st_size > 0


def test_config_honours_data_dir_override(tmp_path, monkeypatch):
    from app import config

    target = tmp_path / "custom-data"
    monkeypatch.setenv("BIZLEDGER_DATA_DIR", str(target))
    assert config._default_data_root() == target.resolve()

    paths = config.AppPaths.create(target)
    assert paths.db_path.parent == target.resolve()
    assert paths.db_path.name == "bizledger.db"
