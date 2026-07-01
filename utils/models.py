from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class AnalyticsResult:
    total_products: int
    total_inventory_value: float
    average_stock: float
    highest_stock_product: Dict[str, Any]
    lowest_stock_product: Dict[str, Any]
    low_stock_products: List[Dict[str, Any]]
    top_expensive_products: List[Dict[str, Any]]
    cheapest_products: List[Dict[str, Any]]
    supplier_summary: List[Dict[str, Any]]
    category_summary: List[Dict[str, Any]]
    warehouse_summary: List[Dict[str, Any]]
    stock_statistics: Dict[str, float]
    inventory_risks: List[str]
    reorder_recommendations: List[Dict[str, Any]]
    missing_values: int
