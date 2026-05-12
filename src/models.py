from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


@dataclass
class ScrapedItem:
    run_id: str
    timestamp: str
    platform: str
    address_id: str
    address: str
    city: str
    zone_type: str
    store_label: str
    source_url: str
    restaurant: str
    product_id: str
    product_name: str
    matched_product: Optional[str]
    item_price: Optional[float]
    delivery_fee: Optional[float]
    service_fee: Optional[float]
    observed_total: Optional[float]
    eta_min: Optional[int]
    eta_max: Optional[int]
    discount_text: Optional[str]
    availability: str
    extraction_scope: str
    evidence_text: Optional[str]
    screenshot_path: Optional[str]
    status: str
    error_message: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
