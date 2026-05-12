from typing import Dict

from playwright.sync_api import Page

from src.scrapers.address_first_menu_scraper import AddressFirstMenuScraper


class DidiFoodScraper(AddressFirstMenuScraper):
    def __init__(self, page: Page, delay_ms: int = 1000, max_retries: int = 3):
        super().__init__(
            page=page,
            platform_name="DiDi Food",
            target_config="didi_food_store_targets.csv",
            allowed_domains=["web.didiglobal.com"],
            home_url="https://web.didiglobal.com/mx/food/",
            wait_text="McDonald",
            delay_ms=delay_ms,
            max_retries=max_retries,
        )
        # DiDi's public SEO pages expose menu text, but the transactional web app
        # redirects to login before showing cart, ETA or checkout fees.
        self.prefer_product_modal = False

    def _search_store_by_address(self, address: Dict[str, str], target: Dict[str, str]) -> None:
        self.page.goto(self.home_url, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()

        address_filled = self._fill_address_like_input(address["address"])
        if address_filled:
            self._click_address_suggestion(address["address"])
            self.page.wait_for_timeout(1800)

        urls = self._target_urls(target)
        if not urls:
            raise RuntimeError("No hay URL configurada para la direcciÃ³n")

        self.page.goto(urls[0], wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()
