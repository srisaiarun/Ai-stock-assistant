from typing import Dict, List, Any
import pandas as pd
from difflib import SequenceMatcher


COMMON_DOMAINS = {
    "inventory": ["stock", "quantity", "sku", "inventory", "supplier", "warehouse", "product", "price"],
    "sales": ["order", "invoice", "revenue", "price", "quantity", "customer", "sales", "date"],
    "hr": ["employee", "salary", "department", "hire", "position", "dob"],
    "finance": ["amount", "account", "balance", "transaction", "revenue", "expense"],
    "healthcare": ["patient", "diagnosis", "treatment", "admission", "dob"],
}


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def detect_domain(df: pd.DataFrame) -> str:
    cols = [c.lower() for c in df.columns]
    scores = {domain: 0.0 for domain in COMMON_DOMAINS}
    for domain, keywords in COMMON_DOMAINS.items():
        for col in cols:
            for kw in keywords:
                scores[domain] += _similar(col, kw)

    best = max(scores.items(), key=lambda x: x[1])
    if best[1] < 1.5:
        return "generic"
    return best[0]


def analyze_schema(df: pd.DataFrame) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    summary["rows"] = int(len(df))
    summary["columns"] = int(len(df.columns))
    summary["column_names"] = list(df.columns)
    summary["dtypes"] = {col: str(dtype) for col, dtype in df.dtypes.items()}
    summary["numeric_columns"] = [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]
    summary["categorical_columns"] = [col for col in df.columns if pd.api.types.is_object_dtype(df[col])]
    summary["date_columns"] = [col for col in df.columns if pd.api.types.is_datetime64_any_dtype(df[col])]
    summary["missing_values"] = int(df.isna().sum().sum())
    summary["duplicate_rows"] = int(df.duplicated().sum())
    summary["memory_usage_bytes"] = int(df.memory_usage(deep=True).sum())
    summary["domain"] = detect_domain(df)
    return summary
