import csv
import io
import re
import unicodedata
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
from fpdf import FPDF


def _safe_text(value: Any, max_word_length: int = 45) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, int):
            return f"{value:,}"
        return f"{value:,.4f}".rstrip('0').rstrip('.')
    if isinstance(value, dict):
        return "; ".join(
            f"{key}: {_safe_text(val, max_word_length)}"
            for key, val in value.items()
        )
    if isinstance(value, list):
        if not value:
            return ""
        if all(isinstance(item, dict) for item in value):
            return " | ".join(
                ", ".join(f"{key}: {_safe_text(val, max_word_length)}" for key, val in item.items())
                for item in value[:5]
            )
        return "; ".join(_safe_text(item, max_word_length) for item in value[:20])
    text = str(value)
    text = text.replace("\r\n", " ").replace("\n", " ").strip()
    if len(text) > 0 and max_word_length > 0:
        text = re.sub(r"(\S{%d})" % max_word_length, r"\1 ", text)
    return text


def _flatten_summary(summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for key, value in summary.items():
        if isinstance(value, dict):
            if key in {"dtypes", "missing_by_column", "unique_counts"}:
                rows.append(
                    {
                        "Metric": key.replace("_", " ").title(),
                        "Value": "; ".join(
                            f"{col}: {_safe_text(val)}" for col, val in value.items()
                        ),
                    }
                )
            else:
                rows.append(
                    {
                        "Metric": key.replace("_", " ").title(),
                        "Value": _safe_text(value),
                    }
                )
        elif isinstance(value, list):
            rows.append(
                {
                    "Metric": key.replace("_", " ").title(),
                    "Value": _safe_text(value),
                }
            )
        else:
            rows.append(
                {
                    "Metric": key.replace("_", " ").title(),
                    "Value": _safe_text(value),
                }
            )
    return rows


def _build_numeric_stats_df(analytics: Dict[str, Any]) -> pd.DataFrame:
    numeric = analytics.get("column_stats", {}).get("numeric", {}) or {}
    rows: List[Dict[str, Any]] = []
    for column, stats in numeric.items():
        rows.append(
            {
                "Column": column,
                "Count": stats.get("count"),
                "Mean": stats.get("mean"),
                "Median": stats.get("median"),
                "Min": stats.get("min"),
                "Max": stats.get("max"),
                "Sum": stats.get("sum"),
                "Std": stats.get("std"),
                "Missing": stats.get("missing"),
                "Unique": stats.get("unique"),
                "Highest Records": _safe_text(stats.get("highest_records_identifiers") or stats.get("highest_records")),
                "Lowest Records": _safe_text(stats.get("lowest_records_identifiers") or stats.get("lowest_records")),
                "Top 5 Rows": _safe_text(stats.get("top_5_rows")),
                "Bottom 5 Rows": _safe_text(stats.get("bottom_5_rows")),
            }
        )
    return pd.DataFrame(rows)


def _build_categorical_stats_df(analytics: Dict[str, Any]) -> pd.DataFrame:
    categorical = analytics.get("column_stats", {}).get("categorical", {}) or {}
    grouped = analytics.get("column_stats", {}).get("grouped_stats", {}) or {}
    rows: List[Dict[str, Any]] = []
    for column, stats in categorical.items():
        rows.append(
            {
                "Column": column,
                "Count": stats.get("count"),
                "Unique": stats.get("unique"),
                "Missing": stats.get("missing"),
                "Top Values": _safe_text(stats.get("top_values")),
                "Grouped Statistics": _safe_text(grouped.get(column, {})),
            }
        )
    return pd.DataFrame(rows)


def _build_correlation_df(correlations: Optional[Dict[str, Any]]) -> pd.DataFrame:
    if not correlations:
        return pd.DataFrame()
    return pd.DataFrame(correlations).round(4)


def analytics_to_excel_bytes(analytics: Dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_rows = _flatten_summary(analytics.get("summary", {}))
        pd.DataFrame(summary_rows).to_excel(writer, sheet_name="Summary", index=False)

        numeric_df = _build_numeric_stats_df(analytics)
        numeric_df.to_excel(writer, sheet_name="Numeric Statistics", index=False)

        categorical_df = _build_categorical_stats_df(analytics)
        categorical_df.to_excel(writer, sheet_name="Categorical Statistics", index=False)

        correlation_df = _build_correlation_df(analytics.get("correlations"))
        if not correlation_df.empty:
            correlation_df.to_excel(writer, sheet_name="Correlations", index=True)

    buffer.seek(0)
    return buffer.getvalue()


def analytics_to_csv(analytics: Dict[str, Any]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Section", "Field", "Value"])

    for row in _flatten_summary(analytics.get("summary", {})):
        writer.writerow(["Summary", row["Metric"], row["Value"]])

    writer.writerow([])
    writer.writerow(["Numeric Statistics", "Column", "Metrics"])
    numeric_df = _build_numeric_stats_df(analytics)
    for _, row in numeric_df.iterrows():
        metric_text = _safe_text({
            "Mean": row["Mean"],
            "Median": row["Median"],
            "Min": row["Min"],
            "Max": row["Max"],
            "Sum": row["Sum"],
            "Std": row["Std"],
            "Top 5 Rows": row["Top 5 Rows"],
            "Bottom 5 Rows": row["Bottom 5 Rows"],
        })
        writer.writerow(["Numeric Statistics", row["Column"], metric_text])

    writer.writerow([])
    writer.writerow(["Categorical Statistics", "Column", "Metrics"])
    categorical_df = _build_categorical_stats_df(analytics)
    for _, row in categorical_df.iterrows():
        metric_text = _safe_text({
            "Top Values": row["Top Values"],
            "Grouped Statistics": row["Grouped Statistics"],
        })
        writer.writerow(["Categorical Statistics", row["Column"], metric_text])

    correlation_df = _build_correlation_df(analytics.get("correlations"))
    if not correlation_df.empty:
        writer.writerow([])
        writer.writerow(["Correlations"] + list(correlation_df.columns))
        for index, row in correlation_df.iterrows():
            writer.writerow([index] + [row[col] for col in correlation_df.columns])

    return buffer.getvalue().encode("utf-8")


def analytics_to_markdown(analytics: Dict[str, Any]) -> str:
    lines: List[str] = ["# AI Dataset Analytics", ""]
    lines.append("## Summary")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    for row in _flatten_summary(analytics.get("summary", {})):
        lines.append(f"| {row['Metric']} | {row['Value']} |")

    lines.append("")
    lines.append("## Numeric Statistics")
    numeric_df = _build_numeric_stats_df(analytics)
    if numeric_df.empty:
        lines.append("No numeric columns detected.")
    else:
        lines.append("| Column | Count | Mean | Median | Min | Max | Sum | Std | Missing | Unique | Highest | Lowest | Top 5 | Bottom 5 |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for _, row in numeric_df.iterrows():
            lines.append(
                "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                    row["Column"],
                    row["Count"],
                    row["Mean"],
                    row["Median"],
                    row["Min"],
                    row["Max"],
                    row["Sum"],
                    row["Std"],
                    row["Missing"],
                    row["Unique"],
                    row["Highest Records"],
                    row["Lowest Records"],
                    row["Top 5 Rows"],
                    row["Bottom 5 Rows"],
                )
            )

    lines.append("")
    lines.append("## Categorical Statistics")
    categorical_df = _build_categorical_stats_df(analytics)
    if categorical_df.empty:
        lines.append("No categorical columns detected.")
    else:
        lines.append("| Column | Count | Unique | Missing | Top Values | Grouped Statistics |")
        lines.append("|---|---|---|---|---|---|")
        for _, row in categorical_df.iterrows():
            lines.append(
                "| {} | {} | {} | {} | {} | {} |".format(
                    row["Column"],
                    row["Count"],
                    row["Unique"],
                    row["Missing"],
                    row["Top Values"],
                    row["Grouped Statistics"],
                )
            )

    correlation_df = _build_correlation_df(analytics.get("correlations"))
    if not correlation_df.empty:
        lines.append("")
        lines.append("## Correlations")
        header = "| Column | " + " | ".join(correlation_df.columns) + " |"
        lines.append(header)
        lines.append("|---" + "|---" * len(correlation_df.columns) + "|")
        for index, row in correlation_df.iterrows():
            row_text = " | ".join(str(row[col]) for col in correlation_df.columns)
            lines.append(f"| {index} | {row_text} |")

    sample_rows = analytics.get("summary", {}).get("sample_rows", [])
    if sample_rows:
        lines.append("")
        lines.append("## Sample Rows")
        keys = list(sample_rows[0].keys())
        header = "| " + " | ".join(keys) + " |"
        lines.append(header)
        lines.append("|" + "---|" * len(keys))
        for row in sample_rows[:5]:
            row_values = [str(row.get(key, "")) for key in keys]
            lines.append("| " + " | ".join(row_values) + " |")

    return "\n".join(lines)


def _to_pdf_safe_text(value: Any) -> str:
    text = _safe_text(value)
    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("latin-1", "replace").decode("latin-1")


def _pdf_maybe_page_break(pdf: FPDF, line_height: float = 6) -> None:
    if pdf.get_y() > pdf.h - pdf.b_margin - line_height * 6:
        pdf.add_page()


def _pdf_write_label_value(pdf: FPDF, label: str, value: str, label_width: float = 45, line_height: float = 6) -> None:
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(label_width, line_height, _to_pdf_safe_text(label) + ":", border=0)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(pdf.w - pdf.r_margin - pdf.l_margin - label_width, line_height, _to_pdf_safe_text(value))


def _pdf_section_title(pdf: FPDF, title: str) -> None:
    _pdf_maybe_page_break(pdf, line_height=10)
    pdf.set_font("Helvetica", "B", 13)
    width = pdf.w - pdf.l_margin - pdf.r_margin
    pdf.multi_cell(width, 8, _to_pdf_safe_text(title))
    pdf.ln(1)


def _pdf_table_pair(pdf: FPDF, rows: List[Dict[str, Any]], columns: List[str]) -> None:
    for row in rows:
        for col in columns:
            _pdf_write_label_value(pdf, col, _safe_text(row.get(col, "")))
        pdf.ln(1)


def _pdf_render_sample_rows(pdf: FPDF, sample_rows: List[Dict[str, Any]]) -> None:
    if not sample_rows:
        return
    _pdf_section_title(pdf, "Sample Rows")
    for index, row in enumerate(sample_rows[:5], start=1):
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(0, 6, f"Row {index}")
        pdf.set_font("Helvetica", "", 10)
        for key, value in row.items():
            _pdf_write_label_value(pdf, str(key), _safe_text(value))
        pdf.ln(1)


def analytics_to_pdf_bytes(analytics: Dict[str, Any]) -> bytes:
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    page_width = getattr(pdf, "epw", pdf.w - pdf.l_margin - pdf.r_margin)

    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(page_width, 10, _to_pdf_safe_text("AI Dataset Analytics Report"))
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(page_width, 6, _to_pdf_safe_text(f"Generated: {datetime.utcnow().isoformat(timespec='seconds')} UTC"))
    pdf.ln(2)

    summary = analytics.get("summary", {})
    _pdf_section_title(pdf, "Dataset Summary")
    for row in _flatten_summary(summary):
        _pdf_write_label_value(pdf, row["Metric"], row["Value"])

    numeric_df = _build_numeric_stats_df(analytics)
    if not numeric_df.empty:
        _pdf_section_title(pdf, "Numeric Column Statistics")
        for _, row in numeric_df.iterrows():
            _pdf_write_label_value(pdf, "Column", str(row["Column"]))
            _pdf_write_label_value(pdf, "Count", str(row["Count"]))
            _pdf_write_label_value(pdf, "Mean", str(row["Mean"]))
            _pdf_write_label_value(pdf, "Median", str(row["Median"]))
            _pdf_write_label_value(pdf, "Min", str(row["Min"]))
            _pdf_write_label_value(pdf, "Max", str(row["Max"]))
            _pdf_write_label_value(pdf, "Sum", str(row["Sum"]))
            _pdf_write_label_value(pdf, "Std", str(row["Std"]))
            _pdf_write_label_value(pdf, "Missing", str(row["Missing"]))
            _pdf_write_label_value(pdf, "Unique", str(row["Unique"]))
            _pdf_write_label_value(pdf, "Highest Records", _safe_text(row["Highest Records"]))
            _pdf_write_label_value(pdf, "Lowest Records", _safe_text(row["Lowest Records"]))
            _pdf_write_label_value(pdf, "Top 5 Rows", _safe_text(row["Top 5 Rows"]))
            _pdf_write_label_value(pdf, "Bottom 5 Rows", _safe_text(row["Bottom 5 Rows"]))
            pdf.ln(1)

    categorical_df = _build_categorical_stats_df(analytics)
    if not categorical_df.empty:
        _pdf_section_title(pdf, "Categorical Column Statistics")
        for _, row in categorical_df.iterrows():
            _pdf_write_label_value(pdf, "Column", str(row["Column"]))
            _pdf_write_label_value(pdf, "Count", str(row["Count"]))
            _pdf_write_label_value(pdf, "Unique", str(row["Unique"]))
            _pdf_write_label_value(pdf, "Missing", str(row["Missing"]))
            _pdf_write_label_value(pdf, "Top Values", str(row["Top Values"]))
            _pdf_write_label_value(pdf, "Grouped Statistics", str(row["Grouped Statistics"]))
            pdf.ln(1)

    correlations = analytics.get("correlations") or {}
    if correlations:
        _pdf_section_title(pdf, "Correlation Matrix")
        cor_df = _build_correlation_df(correlations)
        if not cor_df.empty:
            width = pdf.w - pdf.l_margin - pdf.r_margin
            headers = ["Field"] + list(cor_df.columns)
            pdf.set_font("Helvetica", "B", 10)
            pdf.multi_cell(width, 6, _to_pdf_safe_text(" | ".join(headers)))
            pdf.set_font("Helvetica", "", 10)
            for index, row in cor_df.iterrows():
                values = [str(index)] + [str(row[col]) for col in cor_df.columns]
                pdf.multi_cell(width, 6, _to_pdf_safe_text(" | ".join(values)))
            pdf.ln(1)

    _pdf_render_sample_rows(pdf, summary.get("sample_rows", []))

    output = pdf.output(dest="S")
    if isinstance(output, (bytes, bytearray)):
        return bytes(output)
    return output.encode("latin-1", "replace")
