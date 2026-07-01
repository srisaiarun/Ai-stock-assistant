from typing import Any, Dict, List, Optional, Tuple
import re
import pandas as pd
from difflib import SequenceMatcher
from utils.intent import detect_operation
from utils.column_mapper import map_columns


class QueryPlan:
    def __init__(self, operation: str, target: Optional[str] = None, filters: Optional[List[Tuple[str, str, Any]]] = None):
        self.operation = operation
        self.target = target
        self.filters = filters or []


def parse_filters(question: str) -> List[Tuple[str, str, Any]]:
    # Very simple filter parser: look for patterns like Column = Value or Column is Value
    filters = []
    matches = re.findall(r"([\w\s]+?)\s*(?:=|is|==)\s*([\w\-\@\.]+)", question)
    for m in matches:
        col = m[0].strip()
        val = m[1].strip()
        filters.append((col, "=", val))
    return filters


def plan_query(question: str, df: pd.DataFrame) -> QueryPlan:
    op = detect_operation(question) or "summary"
    col_map = map_columns(df)

    # Attempt to find a target column by fuzzy matching tokens in question to column names
    tokens = re.findall(r"\w+", question.lower())
    best_col = None
    best_score = 0.0
    for col in df.columns:
        for t in tokens:
            score = SequenceMatcher(None, col.lower(), t).ratio()
            if score > best_score:
                best_score = score
                best_col = col

    filters = parse_filters(question)
    return QueryPlan(operation=op, target=best_col, filters=filters)


def execute_plan(plan: QueryPlan, df: pd.DataFrame) -> Dict[str, Any]:
    # Apply filters
    qdf = df.copy()
    for col, op, val in plan.filters:
        if col in qdf.columns:
            qdf = qdf[qdf[col].astype(str) == val]

    result = {"operation": plan.operation, "target": plan.target}
    if plan.operation in ("average", "mean") and plan.target:
        try:
            s = pd.to_numeric(qdf[plan.target], errors="coerce")
            result["value"] = float(s.mean())
        except Exception:
            result["value"] = None
    elif plan.operation in ("sum", "total") and plan.target:
        s = pd.to_numeric(qdf[plan.target], errors="coerce")
        result["value"] = float(s.sum())
    elif plan.operation in ("count",):
        result["value"] = int(len(qdf))
    elif plan.operation in ("min", "minimum") and plan.target:
        s = pd.to_numeric(qdf[plan.target], errors="coerce")
        result["value"] = float(s.min())
    elif plan.operation in ("max", "maximum") and plan.target:
        s = pd.to_numeric(qdf[plan.target], errors="coerce")
        result["value"] = float(s.max())
    else:
        # Fallback: provide top 5 rows
        result["rows"] = qdf.head(5).to_dict(orient="records")
    return result
