from __future__ import annotations

from typing import Dict
from urllib.parse import quote_plus

from playwright.sync_api import Page

from src.scrapers.address_first_menu_scraper import AddressFirstMenuScraper
from src.services.text_parser import page_is_unavailable


class UberEatsScraper(AddressFirstMenuScraper):
    SEARCH_URLS = [
        "https://www.ubereats.com/mx/search?q={query}",
        "https://www.ubereats.com/mx-en/search?q={query}",
    ]

    def __init__(self, page: Page, delay_ms: int = 1000, max_retries: int = 3):
        super().__init__(
            page=page,
            platform_name="Uber Eats",
            target_config="uber_eats_store_targets.csv",
            allowed_domains=["ubereats.com", "www.ubereats.com"],
            home_url="https://www.ubereats.com/mx",
            wait_text="McDonald",
            delay_ms=delay_ms,
            max_retries=max_retries,
        )

    def _search_store_by_address(self, address: Dict[str, str], target: Dict[str, str]) -> None:
        self._reset_delivery_state()
        self.page.goto(self.home_url, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()

        if not self._set_delivery_address(address["address"]):
            raise RuntimeError("Uber Eats no confirmo la direccion de entrega")

        if self._open_configured_store_if_available(address, target):
            return

        store_url = None
        for template in self.SEARCH_URLS:
            self.page.goto(template.format(query=quote_plus("McDonald's")), wait_until="domcontentloaded", timeout=70000)
            self.page.wait_for_timeout(self.delay_ms)
            self._accept_popups()
            self._wait_network_quiet()
            self._scroll_menu()
            store_url = self._best_store_link(
                base_url="https://www.ubereats.com/",
                include_terms=["mcdonald", "mcdonalds", "mcdonald's", "store"],
                exclude_terms=["facebook", "instagram", "terms", "privacy", "gift", "help", "dummy", "oaxaca"],
            )
            if store_url:
                break

        if not store_url:
            raise RuntimeError("No se encontró un restaurante McDonald's después de setear dirección")

        self.page.goto(store_url, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()
        if not self._page_has_delivery_address(address["address"], visible_prefix_chars=2200):
            raise RuntimeError("Uber Eats cargo restaurante con una direccion distinta a la solicitada")

    def _open_configured_store_if_available(self, address: Dict[str, str], target: Dict[str, str]) -> bool:
        for url in self._target_urls(target):
            try:
                self.page.goto(url, wait_until="domcontentloaded", timeout=70000)
                self.page.wait_for_timeout(self.delay_ms)
                self._accept_popups()
                self._wait_network_quiet()
                self._scroll_menu()
                text = self._body_text()
                if page_is_unavailable(text):
                    continue
                self._validate_menu_text(text)
                if not self._page_has_delivery_address(address["address"], visible_prefix_chars=2200):
                    continue
                return True
            except Exception:
                continue
        return False

    def _set_delivery_address(self, address_text: str) -> bool:
        selectors = [
            "input[placeholder*='dirección de entrega' i]",
            "input[placeholder*='direccion de entrega' i]",
            "input[placeholder*='delivery address' i]",
            "input[type='text']",
        ]
        loc = None
        for selector in selectors:
            try:
                candidate = self.page.locator(selector).first
                if candidate.count() > 0 and candidate.is_visible(timeout=1200):
                    loc = candidate
                    break
            except Exception:
                continue
        if not loc:
            return False

        try:
            loc.click(timeout=2500)
            loc.fill(address_text, timeout=3500)
            self.page.wait_for_timeout(900)
            loc.press("ArrowDown", timeout=1200)
            self.page.wait_for_timeout(250)
            loc.press("Enter", timeout=1200)
            self.page.wait_for_timeout(3500)
        except Exception:
            return False

        return self._page_has_delivery_address(address_text, visible_prefix_chars=2200) or "pl=" in (self.page.url or "")
