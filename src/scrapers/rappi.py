from __future__ import annotations

import re
from typing import Dict, List
from urllib.parse import quote_plus

from playwright.sync_api import Page

from src.scrapers.address_first_menu_scraper import AddressFirstMenuScraper
from src.services.text_parser import normalize_text


class RappiScraper(AddressFirstMenuScraper):
    LISTING_URL = "https://www.rappi.com.mx/ciudad-de-mexico/restaurantes/delivery/706-mcdonald-s"
    SEARCH_URL = "https://www.rappi.com.mx/search?query={query}"
    EXCLUDED_TERMS = ["desayuno", "postres", "pollos", "helado", "cajita feliz"]

    def __init__(self, page: Page, delay_ms: int = 1000, max_retries: int = 3):
        super().__init__(
            page=page,
            platform_name="Rappi",
            target_config="rappi_store_targets.csv",
            allowed_domains=["rappi.com.mx", "www.rappi.com.mx"],
            home_url="https://www.rappi.com.mx/",
            wait_text="McDonald",
            delay_ms=delay_ms,
            max_retries=max_retries,
        )
        self.prefer_product_modal = True

    def _search_store_by_address(self, address: Dict[str, str], target: Dict[str, str]) -> None:
        self._reset_delivery_state()
        self.page.goto(self.home_url, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()

        address_confirmed = self._set_delivery_address(address["address"])

        # After address selection, use Rappi's McDonald's listing. Rappi generally sorts
        # the listing according to the selected delivery area.
        self.page.goto(self.LISTING_URL, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()
        self._wait_network_quiet()
        self._scroll_menu()

        preferred = target.get("preferred_store_keyword", "")
        fallback = target.get("fallback_store_keyword", "")
        if self._current_page_is_mcdonalds_menu():
            if not address_confirmed:
                self._validate_target_store(preferred, fallback)
            return

        url = self._find_best_mcdonalds_link(preferred, fallback, require_target_match=not address_confirmed)

        if not url:
            for query in self._search_queries(preferred, fallback):
                self.page.goto(self.SEARCH_URL.format(query=quote_plus(query)), wait_until="domcontentloaded", timeout=70000)
                self.page.wait_for_timeout(self.delay_ms)
                self._accept_popups()
                self._wait_network_quiet()
                self._scroll_menu()
                if self._current_page_is_mcdonalds_menu():
                    if not address_confirmed:
                        self._validate_target_store(preferred, fallback)
                    return
                url = self._find_best_mcdonalds_link(preferred, fallback, require_target_match=not address_confirmed)
                if url:
                    break

        if not url:
            raise RuntimeError("No se encontró un link de McDonald's después de setear dirección")

        self.page.goto(url, wait_until="domcontentloaded", timeout=70000)
        self.page.wait_for_timeout(self.delay_ms)
        self._accept_popups()
        if not address_confirmed:
            self._validate_target_store(preferred, fallback)

    def _set_delivery_address(self, address_text: str) -> bool:
        address_input = self._rappi_address_input()
        if not address_input:
            self._open_current_address_selector()
            self.page.wait_for_timeout(900)
            address_input = self._rappi_address_input()
        if not address_input:
            return False

        try:
            address_input.click(timeout=2500)
            address_input.fill(address_text, timeout=3500)
            self.page.wait_for_timeout(1500)
        except Exception:
            return False

        clicked = self._click_address_suggestion(address_text)
        if not clicked:
            clicked = self._click_rappi_scored_address_suggestion(address_text)
        if not clicked:
            return False

        self.page.wait_for_timeout(2500)
        return self._page_has_delivery_address(address_text)

    def _rappi_address_input(self):
        selectors = [
            "input[placeholder*='Dónde quieres recibir' i]",
            "input[placeholder*='Donde quieres recibir' i]",
            "input[placeholder*='recibir tu compra' i]",
            "input[placeholder*='dirección' i]",
            "input[placeholder*='direccion' i]",
            "input[placeholder*='entrega' i]",
            "input[type='text']",
            "input:not([type])",
        ]
        for selector in selectors:
            try:
                candidate = self.page.locator(selector).first
                if candidate.count() > 0 and candidate.is_visible(timeout=900):
                    return candidate
            except Exception:
                continue
        return None

    def _open_current_address_selector(self) -> bool:
        try:
            handle = self.page.evaluate_handle(
                r"""
                () => {
                  const normalize = (s) => (s || '')
                    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
                    .toLowerCase().replace(/\s+/g, ' ').trim();
                  const nodes = Array.from(document.querySelectorAll('body *'));
                  const candidates = [];
                  for (const node of nodes) {
                    const rect = node.getBoundingClientRect();
                    if (!rect.width || !rect.height) continue;
                    const text = (node.innerText || '').trim();
                    const normalized = normalize(text);
                    if (text.length < 8 || text.length > 180) continue;
                    if (!/(avenida|av\.|calle|colonia|cdmx|miguel hidalgo|cuauhtemoc|benito juarez)/i.test(normalized)) continue;
                    let score = 100 - text.length / 4;
                    if (normalized.includes('ingreso')) score -= 40;
                    candidates.push({ node, score });
                  }
                  candidates.sort((a, b) => b.score - a.score);
                  return candidates.length ? candidates[0].node : null;
                }
                """
            )
            element = handle.as_element()
            if not element:
                return False
            element.click(timeout=2500)
            return True
        except Exception:
            return False

    def _click_address_suggestion(self, address_text: str) -> bool:
        street = address_text.split(",")[0].strip()
        fragments = [
            street,
            re.sub(r"^Av\.?\s+", "Avenida ", street, flags=re.IGNORECASE),
            re.sub(r"^Av\.?\s+", "", street, flags=re.IGNORECASE),
        ]
        for fragment in [item for item in fragments if len(item) >= 6]:
            try:
                candidate = self.page.get_by_text(re.compile(re.escape(fragment), re.IGNORECASE)).first
                if candidate.count() > 0 and candidate.is_visible(timeout=1200):
                    candidate.click(timeout=2500)
                    return True
            except Exception:
                continue
        return False

    def _click_rappi_scored_address_suggestion(self, address_text: str) -> bool:
        try:
            handle = self.page.evaluate_handle(
                r"""
                (addressText) => {
                  const normalize = (s) => (s || '')
                    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
                    .replace(/[^0-9a-zA-Z]+/g, ' ')
                    .toLowerCase().replace(/\s+/g, ' ').trim();
                  const stop = new Set(['av', 'avenida', 'calle', 'cdmx', 'ciudad', 'mexico']);
                  const tokens = normalize(addressText).split(' ').filter(t => t.length >= 3 && !stop.has(t));
                  const numbers = tokens.filter(t => /^\d+$/.test(t));
                  const nodes = Array.from(document.querySelectorAll('body *'));
                  const candidates = [];
                  for (const node of nodes) {
                    const rect = node.getBoundingClientRect();
                    if (!rect.width || !rect.height) continue;
                    const text = (node.innerText || '').trim();
                    if (text.length < 8 || text.length > 220) continue;
                    const normalized = normalize(text);
                    let score = 0;
                    for (const token of tokens) {
                      if (normalized.includes(token)) score += /^\d+$/.test(token) ? 8 : 4;
                    }
                    if (numbers.length && !numbers.some(n => normalized.includes(n))) score -= 10;
                    if (normalized.includes('usa tu ubicacion') || normalized.includes('iniciar sesion')) score -= 20;
                    if (score > 8) candidates.push({ node, score, length: text.length });
                  }
                  candidates.sort((a, b) => b.score - a.score || a.length - b.length);
                  return candidates.length ? candidates[0].node : null;
                }
                """,
                address_text,
            )
            element = handle.as_element()
            if not element:
                return False
            element.click(timeout=2500)
            return True
        except Exception:
            return False

    def _current_page_is_mcdonalds_menu(self) -> bool:
        try:
            url = self.page.url or ""
            if "/restaurantes/" not in url or "mcdonald" not in url:
                return False
            text = normalize_text(self._body_text())
            return "mcdonald" in text and any(term in text for term in ["big mac", "mcnuggets", "mctrio"])
        except Exception:
            return False

    def _search_queries(self, preferred: str, fallback: str) -> List[str]:
        terms = [term for term in [preferred, fallback] if term]
        queries = [f"McDonald's {term}" for term in terms]
        queries.extend([f"McDonalds {term}" for term in terms])
        return queries or ["McDonald's"]

    def _validate_target_store(self, preferred: str = "", fallback: str = "") -> None:
        terms = [normalize_text(term) for term in [preferred, fallback] if term]
        if not terms:
            return
        try:
            text = normalize_text(self._body_text())
        except Exception:
            return
        if any(term in text for term in terms):
            return
        raise RuntimeError("Rappi cargo un McDonald's, pero no coincide con la zona objetivo configurada")

    def _find_best_mcdonalds_link(self, preferred: str = "", fallback: str = "", require_target_match: bool = False) -> str | None:
        preferred_norm = normalize_text(preferred)
        fallback_norm = normalize_text(fallback)
        target_terms = [term for term in [preferred_norm, fallback_norm] if term]
        links = self.page.locator("a")
        count = min(links.count(), 900)
        candidates: List[tuple[float, str]] = []

        for index in range(count):
            try:
                link = links.nth(index)
                text = (link.inner_text(timeout=500) or "").strip()
                href = link.get_attribute("href") or ""
                combined = normalize_text(f"{text} {href}")
                if not href:
                    continue
                if "mcdon" not in combined:
                    continue
                if "restaurantes" not in combined and "/restaurant" not in combined:
                    continue
                if any(term in combined for term in self.EXCLUDED_TERMS):
                    continue
                if require_target_match and target_terms and not any(term in combined for term in target_terms):
                    continue

                score = 100.0
                if preferred_norm and preferred_norm in combined:
                    score += 50
                if fallback_norm and fallback_norm in combined:
                    score += 25
                if "big mac" in combined or "mcnuggets" in combined or "mctrio" in combined:
                    score += 10
                score -= min(len(combined), 500) / 100
                candidates.append((score, href if href.startswith("http") else f"https://www.rappi.com.mx{href}"))
            except Exception:
                continue

        candidates.sort(reverse=True)
        return candidates[0][1] if candidates else None
