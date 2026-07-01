import io
from typing import Any, Dict, List

import pandas as pd
from fpdf import FPDF


def analytics_to_excel_bytes(analytics: Dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame([
            {"Metric": "Total products", "Value": analytics.get("total_products", 0)},
            {"Metric": "Total inventory value", "Value": analytics.get("total_inventory_value", 0.0)},
            {"Metric": "Average stock", "Value": analytics.get("average_stock", 0.0)},
            {"Metric": "Missing values", "Value": analytics.get("missing_values", 0)},
        ]).to_excel(writer, sheet_name="Summary", index=False)

        if analytics.get("supplier_summary"):
            pd.DataFrame(analytics["supplier_summary"]).to_excel(writer, sheet_name="Suppliers", index=False)
        if analytics.get("category_summary"):
            pd.DataFrame(analytics["category_summary"]).to_excel(writer, sheet_name="Categories", index=False)
        if analytics.get("warehouse_summary"):
            pd.DataFrame(analytics["warehouse_summary"]).to_excel(writer, sheet_name="Warehouses", index=False)
        if analytics.get("low_stock_products"):
            pd.DataFrame(analytics["low_stock_products"]).to_excel(writer, sheet_name="LowStock", index=False)
        if analytics.get("reorder_recommendations"):
            pd.DataFrame(analytics["reorder_recommendations"]).to_excel(writer, sheet_name="Reorder", index=False)

    buffer.seek(0)
    return buffer.getvalue()


def analytics_to_pdf_bytes(analytics: Dict[str, Any]) -> bytes:
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "ERP Inventory Analytics Report", ln=True)
    pdf.set_font("Helvetica", "", 11)
    pdf.ln(4)

    sections = [
        ("Summary", [
            f"Total products: {analytics.get('total_products', 0)}",
            f"Total inventory value: {analytics.get('total_inventory_value', 0.0):,.2f}",
            f"Average stock: {analytics.get('average_stock', 0.0):,.2f}",
            f"Missing values: {analytics.get('missing_values', 0)}",
        ]),
        ("Inventory Risks", analytics.get("inventory_risks", [])),
    ]

    for title, items in sections:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, title, ln=True)
        pdf.set_font("Helvetica", "", 11)
        for item in items:
            pdf.multi_cell(0, 6, f"- {item}")
        pdf.ln(2)

    def write_table(title: str, rows: List[Dict[str, Any]]):
        if not rows:
            return
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, title, ln=True)
        pdf.set_font("Helvetica", "", 10)
        headers = list(rows[0].keys())[:4]
        row_format = " | ".join(headers)
        pdf.multi_cell(0, 6, row_format)
        for row in rows[:5]:
            values = [str(row.get(key, "")) for key in headers]
            pdf.multi_cell(0, 6, " | ".join(values))
        pdf.ln(2)

    write_table("Top expensive products", analytics.get("top_expensive_products", []))
    write_table("Low stock products", analytics.get("low_stock_products", []))
    write_table("Reorder recommendations", analytics.get("reorder_recommendations", []))

    return pdf.output(dest="S").encode("latin-1")
