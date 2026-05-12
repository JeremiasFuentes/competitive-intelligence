from abc import ABC, abstractmethod
from typing import Any, Dict, List

from src.models import ScrapedItem


class BaseScraper(ABC):
    platform_name: str

    @abstractmethod
    def collect(
        self,
        run_id: str,
        addresses: List[Dict[str, str]],
        products: List[Dict[str, Any]],
        restaurant_target: str,
    ) -> List[ScrapedItem]:
        raise NotImplementedError
