from typing import Dict, Any
import io
import pandas as pd


def analytics_to_csv(analytics: Dict[str, Any]) -> bytes:
    buffer = io.StringIO()
    df = pd.DataFrame([{
        "metric": "total_products",
        "value": analytics.get("total_products", "")
    }, {
        "metric": "total_inventory_value",
        "value": analytics.get("total_inventory_value", "")
    }])
    df.to_csv(buffer, index=False)
    return buffer.getvalue().encode("utf-8")


def analytics_to_markdown(analytics: Dict[str, Any]) -> str:
    lines = ["# Analytics Summary", ""]
    for k, v in analytics.items():
        lines.append(f"- **{k}**: {v}")
    return "\n".join(lines)
