from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any, Dict, List

from src.models import ScrapedItem
from src.scrapers.base import BaseScraper


class DemoScraper(BaseScraper):
    def __init__(self, platform_name: str, seed: int = 17):
        self.platform_name = platform_name
        self.random = random.Random(seed + len(platform_name))

    def collect(self, run_id: str, addresses: List[Dict[str, str]], products: List[Dict[str, Any]], restaurant_target: str) -> List[ScrapedItem]:
        rows: List[ScrapedItem] = []
        platform_multiplier = {"Rappi": 1.02, "Uber Eats": 0.99, "DiDi Food": 0.97}.get(self.platform_name, 1)
        base_prices = {"quarter_pounder": 105, "big_mac": 92, "nuggets_10": 118}
        for address in addresses:
            for product in products:
                base = base_prices.get(product["product_id"], 100)
                price = round(base * platform_multiplier + self.random.uniform(-6, 6), 2)
                eta = None if self.platform_name != "Rappi" else self.random.randint(18, 35)
                rows.append(ScrapedItem(
                    run_id=run_id,
                    timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    platform=self.platform_name,
                    address_id=address["address_id"],
                    address=address["address"],
                    city=address["city"],
                    zone_type=address["zone_type"],
                    store_label=f"{restaurant_target} demo",
                    source_url="demo",
                    restaurant=restaurant_target,
                    product_id=product["product_id"],
                    product_name=product["display_name"],
                    matched_product=product["display_name"],
                    item_price=price,
                    delivery_fee=None,
                    service_fee=None,
                    observed_total=None,
                    eta_min=eta,
                    eta_max=eta,
                    discount_text="Promo visible" if self.random.random() < 0.5 else None,
                    availability="available",
                    extraction_scope="demo",
                    evidence_text=product["display_name"],
                    screenshot_path=None,
                    status="success",
                    error_message=None,
                ))
        return rows
