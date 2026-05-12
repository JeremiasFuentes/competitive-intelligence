from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urljoin

from playwright.sync_api import Page

from src.scrapers.menu_page_scraper import MenuPageScraper
from src.services.text_parser import normalize_text


class AddressFirstMenuScraper(MenuPageScraper, ABC):
    """Menu scraper that first tries the real address/search flow.

    If the address-driven flow fails, it falls back to configured public store URLs,
    but still respects the global max_retries per address/platform.
    """

    def __init__(
        self,
        page: Page,
        platform_name: str,
        target_config: str,
        allowed_domains: List[str],
        home_url: str,
        wait_text: str = "McDonald",
        delay_ms: int = 1000,
        max_retries: int = 3,
    ):
        super().__init__(
            page=page,
            platform_name=platform_name,
            target_config=target_config,
            allowed_domains=allowed_domains,
            wait_text=wait_text,
            delay_ms=delay_ms,
            max_retries=max_retries,
        )
        self.home_url = home_url

    def _reset_delivery_state(self) -> None:
        """Clear platform state so each address starts from a clean session."""
        try:
            self.page.context.clear_cookies()
        except Exception:
            pass
        try:
            self.page.goto(self.home_url, wait_until="domcontentloaded", timeout=70000)
            self.page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            self.page.goto("about:blank", wait_until="domcontentloaded", timeout=10000)
        except Exception:
            pass

    def _page_has_delivery_address(self, address_text: str, visible_prefix_chars: int = 1600) -> bool:
        try:
            text = normalize_text(self._body_text()[:visible_prefix_chars])
        except Exception:
            return False

        tokens = [
            token
            for token in normalize_text(address_text).split()
            if len(token) >= 3 and token not in {"avenida", "calle", "cdmx", "ciudad", "mexico"}
        ]
        numbers = [token for token in tokens if token.isdigit()]
        words = [token for token in tokens if not token.isdigit()]
        has_number = not numbers or any(number in text for number in numbers)
        matched_words = sum(1 for token in words if token in text)
        return has_number and matched_words >= 1

    def _open_target(self, address: Dict[str, str], target: Dict[str, str]) -> Tuple[str, str]:
        attempts: List[Tuple[str, Optional[str]]] = [("address_search", None)]
        for url in self._target_urls(target):
            attempts.append(("configured_fallback", url))
        attempts = attempts[: self.max_retries]

        last_error = ""
        last_text = ""
        last_url = ""

        for attempt_number, (strategy, url) in enumerate(attempts, start=1):
            try:
                if strategy == "address_search":
                    print(
                        f"[{self.platform_name}] {address['address_id']} intento {attempt_number}/{self.max_retries}: "
                        f"address search -> {address['address']}"
                    )
                    resolved_url, text = self._open_by_address_search(address, target)
                else:
                    assert url is not None
                    print(f"[{self.platform_name}] {address['address_id']} intento {attempt_number}/{self.max_retries}: {url}")
                    resolved_url, text = self._open_public_url_once(url)

                last_text = text
                last_url = resolved_url
                self._save_debug(address["address_id"], text)
                return resolved_url, text

            except Exception as exc:
                last_error = str(exc)
                self._save_failure(address["address_id"], attempt_number, url or strategy, last_error)
                try:
                    self.page.goto("about:blank", wait_until="domcontentloaded", timeout=10000)
                except Exception:
                    pass

        if last_text and len(last_text.strip()) >= 250 and not self._bad_page(last_text):
            self._save_debug(address["address_id"], last_text)
            return last_url, last_text

        raise RuntimeError(f"Falló navegación después de {self.max_retries} intentos. Último error: {last_error}")

    def _open_public_url_once(self, url: str) -> Tuple[str, str]:
        self.page.goto(url, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._validate_domain()
        self._accept_popups()
        self._validate_domain()
        self._wait_network_quiet()
        self._scroll_menu()
        text = self._body_text()
        self._validate_menu_text(text)
        return self.page.url, text

    def _open_by_address_search(self, address: Dict[str, str], target: Dict[str, str]) -> Tuple[str, str]:
        self._search_store_by_address(address, target)
        self._validate_domain()
        self._wait_network_quiet()
        self._scroll_menu()
        text = self._body_text()
        self._validate_menu_text(text)
        return self.page.url, text

    def _validate_menu_text(self, text: str) -> None:
        if self._bad_page(text):
            raise RuntimeError("La página cargada no corresponde a un menú público")

        normalized = normalize_text(text)
        if self.wait_text and normalize_text(self.wait_text) not in normalized:
            if not any(token in normalized for token in ["big mac", "mcnuggets", "mctrio", "mctrío"]):
                raise RuntimeError(f"No se encontró texto esperado: {self.wait_text}")

        if len(text.strip()) < 250:
            raise RuntimeError("La página cargó poco contenido visible")

    @abstractmethod
    def _search_store_by_address(self, address: Dict[str, str], target: Dict[str, str]) -> None:
        pass

    def _fill_address_like_input(self, address_text: str) -> bool:
        selectors = [
            "input[placeholder*='dirección' i]",
            "input[placeholder*='direccion' i]",
            "input[placeholder*='address' i]",
            "input[aria-label*='dirección' i]",
            "input[aria-label*='direccion' i]",
            "input[aria-label*='address' i]",
            "input[type='search']",
            "input[type='text']",
            "input:not([type])",
        ]
        for selector in selectors:
            try:
                loc = self.page.locator(selector).first
                if loc.count() > 0 and loc.is_visible(timeout=1200):
                    loc.click(timeout=2500)
                    loc.fill(address_text, timeout=3500)
                    self.page.wait_for_timeout(900)
                    self._confirm_address_entry(loc)
                    return True
            except Exception:
                continue
        return False

    def _confirm_address_entry(self, locator=None) -> None:
        for key in ["ArrowDown", "Enter"]:
            try:
                if locator:
                    locator.press(key, timeout=1200)
                else:
                    self.page.keyboard.press(key)
                self.page.wait_for_timeout(500)
            except Exception:
                pass

        self._click_confirmation_button()

        try:
            self.page.keyboard.press("Enter")
            self.page.wait_for_timeout(900)
        except Exception:
            pass

    def _click_address_suggestion(self, address_text: str) -> bool:
        fragments = [
            address_text.split(",")[0].strip(),
            address_text.split()[0].strip() if address_text.split() else "",
            "Ciudad de México",
            "CDMX",
        ]
        fragments = [fragment for fragment in fragments if len(fragment) >= 3]
        for fragment in fragments:
            try:
                candidate = self.page.get_by_text(re.compile(re.escape(fragment), re.IGNORECASE)).first
                if candidate.count() > 0 and candidate.is_visible(timeout=1200):
                    candidate.click(timeout=2500)
                    self.page.wait_for_timeout(900)
                    self._click_confirmation_button()
                    try:
                        self.page.keyboard.press("Enter")
                    except Exception:
                        pass
                    self.page.wait_for_timeout(1600)
                    return True
            except Exception:
                continue
        return False

    def _click_confirmation_button(self) -> bool:
        labels = [
            "Confirmar",
            "Usar esta direcciÃ³n",
            "Usar esta direccion",
            "Entregar aquÃ­",
            "Entregar aqui",
            "Guardar",
            "Continuar",
            "Listo",
            "Done",
            "Deliver here",
            "Save",
        ]
        for label in labels:
            try:
                button = self.page.get_by_role("button", name=re.compile(re.escape(label), re.IGNORECASE)).first
                if button.count() > 0 and button.is_visible(timeout=900):
                    button.click(timeout=1800)
                    self.page.wait_for_timeout(900)
                    return True
            except Exception:
                continue
        return False

    def _fill_search_like_input(self, query: str) -> bool:
        selectors = [
            "input[placeholder*='buscar' i]",
            "input[placeholder*='search' i]",
            "input[aria-label*='buscar' i]",
            "input[aria-label*='search' i]",
            "input[type='search']",
            "input[type='text']",
        ]
        for selector in selectors:
            try:
                loc = self.page.locator(selector).first
                if loc.count() > 0 and loc.is_visible(timeout=1200):
                    loc.click(timeout=2500)
                    loc.fill(query, timeout=3500)
                    self.page.wait_for_timeout(500)
                    self.page.keyboard.press("Enter")
                    self.page.wait_for_timeout(2500)
                    return True
            except Exception:
                continue
        return False

    def _best_store_link(self, base_url: str, include_terms: List[str], exclude_terms: Optional[List[str]] = None) -> Optional[str]:
        exclude_terms = exclude_terms or []
        include_norm = [normalize_text(term) for term in include_terms if term]
        exclude_norm = [normalize_text(term) for term in exclude_terms if term]

        links = self.page.locator("a")
        count = min(links.count(), 900)
        candidates = []
        for index in range(count):
            try:
                link = links.nth(index)
                text = (link.inner_text(timeout=500) or "").strip()
                href = link.get_attribute("href") or ""
                combined = normalize_text(f"{text} {href}")
                if not href or any(term in combined for term in exclude_norm):
                    continue
                if not any(term in combined for term in include_norm):
                    continue
                score = 0
                if "mcdon" in combined:
                    score += 100
                if "store" in combined or "restaurantes" in combined or "food" in combined:
                    score += 40
                if "big mac" in combined or "mcnuggets" in combined:
                    score += 20
                score -= min(len(combined), 500) / 100
                candidates.append((score, urljoin(base_url, href)))
            except Exception:
                continue

        candidates.sort(reverse=True)
        return candidates[0][1] if candidates else None

    def _goto_search_url(self, template: str, query: str) -> None:
        self.page.goto(template.format(query=quote_plus(query)), wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()
        self._wait_network_quiet()
