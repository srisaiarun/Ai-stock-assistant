from typing import Dict, Any
from fpdf import FPDF


def generate_executive_report(analytics: Dict[str, Any], title: str = "Executive Report") -> bytes:
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, title, ln=True)
    pdf.set_font("Helvetica", size=11)
    pdf.ln(4)

    if "summary" in analytics:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Summary", ln=True)
        pdf.set_font("Helvetica", size=11)
        for line in analytics.get("summary", []):
            pdf.multi_cell(0, 6, f"- {line}")
        pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Key Metrics", ln=True)
    pdf.set_font("Helvetica", size=11)
    metrics = analytics.get("metrics", {})
    for k, v in metrics.items():
        pdf.multi_cell(0, 6, f"- {k}: {v}")

    return pdf.output(dest="S").encode("latin-1")
