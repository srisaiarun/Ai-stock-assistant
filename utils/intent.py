from typing import Optional

INTENT_KEYWORDS = {
    "operations": [
        "average",
        "mean",
        "median",
        "mode",
        "min",
        "max",
        "minimum",
        "maximum",
        "sum",
        "total",
        "count",
        "top",
        "bottom",
        "trend",
        "distribution",
        "compare",
        "duplicate",
        "missing",
        "statistics",
        "summary",
        "report",
        "recommend",
        "recommendation",
        "risk",
        "predict",
    ],
    "summary": ["summary", "report", "executive", "analysis", "recommendation", "recommendations"],
}


def detect_operation(question: str) -> Optional[str]:
    q = question.lower()
    for op in INTENT_KEYWORDS["operations"]:
        if op in q:
            return op
    return None


def is_summary_question(question: str) -> bool:
    q = question.lower()
    return any(k in q for k in INTENT_KEYWORDS["summary"])
