from typing import Any, Dict, List

import pandas as pd
import math
import numpy as np


def _sample_records(df: pd.DataFrame, max_rows: int = 5) -> List[Dict[str, Any]]:
    return df.head(max_rows).to_dict(orient="records")

def clean_json(obj):
    """
    Recursively convert pandas/numpy objects into JSON-safe values.
    """

    if isinstance(obj, dict):
        return {k: clean_json(v) for k, v in obj.items()}

    if isinstance(obj, list):
        return [clean_json(v) for v in obj]

    if isinstance(obj, tuple):
        return tuple(clean_json(v) for v in obj)

    if isinstance(obj, (np.integer,)):
        return int(obj)

    if isinstance(obj, (np.floating,)):
        if np.isnan(obj):
            return None
        return float(obj)

    if isinstance(obj, float):
        if math.isnan(obj):
            return None
        if math.isinf(obj):
            return None
        return obj

    if pd.isna(obj):
        return None

    return obj


def potential_primary_keys(df: pd.DataFrame, threshold: float = 0.95) -> List[str]:
    keys = []
    n = len(df)
    if n == 0:
        return keys
    for col in df.columns:
        unique = df[col].nunique(dropna=True)
        ratio = unique / n
        if ratio >= threshold and df[col].isnull().sum() == 0:
            keys.append(col)
    return keys


def detect_identifier_columns(df: pd.DataFrame) -> List[str]:
    """Detect likely identifier columns by name patterns and uniqueness.

    Returns a list of candidate identifier column names.
    """
    candidates = []
    if df is None or df.shape[1] == 0:
        return candidates

    # name-based heuristics
    id_keywords = [
        "id", "product_id", "employee_id", "student_id", "customer_id",
        "invoice_id", "order_id", "code", "sku", "productcode",
    ]

    cols = list(df.columns)
    for col in cols:
        lc = col.lower()
        for kw in id_keywords:
            if lc == kw or lc.endswith("_" + kw) or lc.startswith(kw + "_") or kw in lc:
                candidates.append(col)
                break

    # include high-uniqueness columns (potential primary keys)
    pk = potential_primary_keys(df, threshold=0.98)
    for p in pk:
        if p not in candidates:
            candidates.append(p)

    return candidates


def column_basic_stats(df: pd.DataFrame) -> Dict[str, Any]:
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    categorical = [c for c in df.columns if pd.api.types.is_object_dtype(df[c]) or pd.api.types.is_categorical_dtype(df[c])]

    stats: Dict[str, Any] = {"numeric": {}, "categorical": {}}
    for col in numeric:
        s = pd.to_numeric(df[col], errors="coerce")
        stats["numeric"][col] = {
            "count": int(s.count()),
            "mean": float(round(s.mean(skipna=True), 4)) if s.count() > 0 else None,
            "median": float(round(s.median(skipna=True), 4)) if s.count() > 0 else None,
            "min": float(round(s.min(skipna=True), 4)) if s.count() > 0 else None,
            "max": float(round(s.max(skipna=True), 4)) if s.count() > 0 else None,
            "std": float(round(s.std(skipna=True), 4)) if s.count() > 0 else None,
            "sum": float(round(s.sum(skipna=True), 4)) if s.count() > 0 else None,
            "missing": int(s.isna().sum()),
            "unique": int(s.nunique(dropna=True)),
        }
        # Add a small binned histogram (10 bins) for frontend charts.
        try:
            if int(s.count()) > 0:
                bins = pd.cut(s.dropna(), bins=10, include_lowest=True)
                counts = bins.value_counts(sort=False)
                hist = {str(interval): int(count) for interval, count in counts.items()}
            else:
                hist = {}
        except Exception:
            hist = {}
        stats["numeric"][col]["histogram"] = hist

        # record-level analytics: highest/lowest rows and top/bottom 5 rows
        try:
            if s.count() > 0:
                max_val = s.max()
                min_val = s.min()
                # rows matching max/min (handle duplicates)
                highest_rows = df[s == max_val].to_dict(orient="records") if pd.notna(max_val) else []
                lowest_rows = df[s == min_val].to_dict(orient="records") if pd.notna(min_val) else []

                # top 5 and bottom 5 (by the numeric column)
                top_idx = s.sort_values(ascending=False).head(5).index
                bottom_idx = s.sort_values(ascending=True).head(5).index
                top_rows = df.loc[top_idx].to_dict(orient="records")
                bottom_rows = df.loc[bottom_idx].to_dict(orient="records")

            else:
                highest_rows = []
                lowest_rows = []
                top_rows = []
                bottom_rows = []
        except Exception:
            highest_rows = []
            lowest_rows = []
            top_rows = []
            bottom_rows = []

        stats["numeric"][col]["highest_records"] = highest_rows
        stats["numeric"][col]["lowest_records"] = lowest_rows
        stats["numeric"][col]["top_5_rows"] = top_rows
        stats["numeric"][col]["bottom_5_rows"] = bottom_rows

        # identifier-only summaries
        try:
            id_cols = detect_identifier_columns(df)
            if not id_cols:
                id_cols = potential_primary_keys(df, threshold=0.98)

            highest_ids = []
            lowest_ids = []
            for r in highest_rows:
                entry = {k: r.get(k) for k in id_cols} if id_cols else {}
                entry[col] = r.get(col)
                highest_ids.append(entry)
            for r in lowest_rows:
                entry = {k: r.get(k) for k in id_cols} if id_cols else {}
                entry[col] = r.get(col)
                lowest_ids.append(entry)
        except Exception:
            highest_ids = []
            lowest_ids = []

        stats["numeric"][col]["highest_records_identifiers"] = highest_ids
        stats["numeric"][col]["lowest_records_identifiers"] = lowest_ids

    for col in categorical:
        vals = df[col].dropna().astype(str)
        top = vals.value_counts().head(5).to_dict()
        stats["categorical"][col] = {
            "count": int(vals.count()),
            "unique": int(vals.nunique()),
            "top_values": top,
            "missing": int(df[col].isna().sum()),
        }

    # grouped statistics for categorical columns: for each categorical column, for its top values compute numeric aggregates
    grouped_stats: Dict[str, Any] = {}
    numeric_cols = numeric
    for cat_col in categorical:
        try:
            vc = df[cat_col].fillna("__MISSING__").astype(str).value_counts()
            top_vals = vc.head(20).index.tolist()
            grouped_stats[cat_col] = {}
            for val in top_vals:
                mask = df[cat_col].astype(str) == val
                group_info: Dict[str, Any] = {"count": int(mask.sum())}
                # numeric aggregates per numeric column for this group
                num_agg: Dict[str, Any] = {}
                for ncol in numeric_cols:
                    try:
                        s2 = pd.to_numeric(df.loc[mask, ncol], errors="coerce")
                        if s2.count() > 0:
                            num_agg[ncol] = {
                                "count": int(s2.count()),
                                "mean": float(round(s2.mean(skipna=True), 4)),
                                "sum": float(round(s2.sum(skipna=True), 4)),
                                "min": float(round(s2.min(skipna=True), 4)),
                                "max": float(round(s2.max(skipna=True), 4)),
                                "median": float(round(s2.median(skipna=True), 4)),
                            }
                        else:
                            num_agg[ncol] = None
                    except Exception:
                        num_agg[ncol] = None
                group_info["numeric_aggregates"] = num_agg
                grouped_stats[cat_col][val] = group_info
        except Exception:
            grouped_stats[cat_col] = {}

    stats["grouped_stats"] = grouped_stats

    return stats


def dataset_summary(df: pd.DataFrame) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    summary["rows"] = int(len(df))
    summary["columns"] = int(len(df.columns))
    summary["column_names"] = list(df.columns)
    summary["dtypes"] = {col: str(dtype) for col, dtype in df.dtypes.items()}
    summary["numeric_columns"] = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    summary["categorical_columns"] = [c for c in df.columns if pd.api.types.is_object_dtype(df[c])]
    summary["date_columns"] = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    summary["boolean_columns"] = [c for c in df.columns if pd.api.types.is_bool_dtype(df[c])]
    summary["missing_values_total"] = int(df.isna().sum().sum())
    summary["missing_by_column"] = df.isna().sum().to_dict()
    summary["duplicate_rows"] = int(df.duplicated().sum())
    summary["unique_counts"] = {col: int(df[col].nunique(dropna=True)) for col in df.columns}
    summary["potential_primary_keys"] = potential_primary_keys(df)
    # detect identifier-like columns
    summary["identifier_columns"] = detect_identifier_columns(df)
    summary["sample_rows"] = _sample_records(df, max_rows=5)
    summary["memory_usage_bytes"] = int(df.memory_usage(deep=True).sum())
    return summary


def compute_analytics(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute a generic analytics summary for any CSV dataset.

    Returns a structured dict with numeric and categorical stats, correlations,
    missing/duplicate info, and sample rows. This function must be used
    for all deterministic calculations; the LLM will only receive its output.
    """
    summary = dataset_summary(df)
    column_stats = column_basic_stats(df)
    correlations = None
    numeric_cols = summary.get("numeric_columns", [])
    if len(numeric_cols) >= 2:
        try:
            correlations = df[numeric_cols].corr().to_dict()
        except Exception:
            correlations = None

    analytics: Dict[str, Any] = {
    "summary": summary,
    "column_stats": column_stats,
    "correlations": correlations,
    }

    return clean_json(analytics)

