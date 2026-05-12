import csv
from typing import Any, Dict, List

import yaml

from src.paths import CONFIG_DIR


def load_addresses(limit: int | None = None) -> List[Dict[str, str]]:
    path = CONFIG_DIR / "addresses.csv"
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    return rows[:limit] if limit else rows


def load_products() -> Dict[str, Any]:
    path = CONFIG_DIR / "products.yml"
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_store_targets(filename: str) -> Dict[str, Dict[str, str]]:
    path = CONFIG_DIR / filename
    with path.open(newline="", encoding="utf-8") as file:
        return {row["address_id"]: row for row in csv.DictReader(file)}
