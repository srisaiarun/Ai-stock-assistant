from typing import Dict, Any, List

def suggest_visualizations(schema: Dict[str, Any]) -> List[Dict[str, Any]]:
    visuals = []
    num_cols = schema.get("numeric_columns", [])
    cat_cols = schema.get("categorical_columns", [])

    if num_cols and not cat_cols:
        visuals.append({"type": "histogram", "column": num_cols[0]})
    if cat_cols:
        visuals.append({"type": "bar", "column": cat_cols[0]})
        if len(cat_cols) > 1:
            visuals.append({"type": "pie", "column": cat_cols[0]})
    if len(num_cols) >= 2:
        visuals.append({"type": "scatter", "x": num_cols[0], "y": num_cols[1]})

    return visuals
