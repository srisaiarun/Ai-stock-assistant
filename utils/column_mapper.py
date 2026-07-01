from typing import Dict, List
import pandas as pd
from difflib import SequenceMatcher


SEMANTIC_MAP = {
    "identifier": ["id", "identifier", "product_id", "employee_id", "customer_id", "order_id", "invoice"],
    "quantity": ["qty", "quantity", "stock", "units", "available", "count"],
    "numeric": ["price", "amount", "cost", "revenue", "salary", "income", "total"],
    "date": ["date", "created", "timestamp", "dob", "hire"],
    "category": ["category", "type", "group", "segment"],
    "text": ["name", "title", "description", "notes"],
}


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def map_columns(df: pd.DataFrame) -> Dict[str, str]:
    mapping = {}
    for col in df.columns:
        best_label = "unknown"
        best_score = 0.0
        for label, variants in SEMANTIC_MAP.items():
            for v in variants:
                score = _similar(col, v)
                if score > best_score:
                    best_score = score
                    best_label = label
        mapping[col] = best_label
    return mapping
