from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from playwright.sync_api import Page

from src.config_loader import load_store_targets
from src.models import ScrapedItem
from src.paths import DEBUG_DIR, ROOT_DIR, SCREENSHOTS_DIR
from src.scrapers.base import BaseScraper
from src.scrapers.browser import host_matches
from src.scrapers.product_context import extract_product_context
from src.services.text_parser import normalize_text, page_is_unavailable, parse_context


class MenuPageScraper(BaseScraper):
    def __init__(
        self,
        page: Page,
        platform_name: str,
        target_config: str,
        allowed_domains: List[str],
        wait_text: str = "McDonald",
        delay_ms: int = 1000,
        max_retries: int = 3,
    ):
        self.page = page
        self.platform_name = platform_name
        self.targets = load_store_targets(target_config)
        self.allowed_domains = allowed_domains
        self.wait_text = wait_text
        self.delay_ms = delay_ms
        self.max_retries = max(1, max_retries)
        self.prefer_product_modal = True

    def collect(
        self,
        run_id: str,
        addresses: List[Dict[str, str]],
        products: List[Dict[str, Any]],
        restaurant_target: str,
    ) -> List[ScrapedItem]:
        rows: List[ScrapedItem] = []
        for address in addresses:
            target = self.targets.get(address["address_id"])
            if not target:
                rows.extend(self._missing_target_rows(run_id, address, products, restaurant_target))
                continue

            try:
                resolved_url, page_text = self._open_target(address, target)
                store_label = target.get("store_label") or restaurant_target
                restaurant = self._restaurant_name(page_text, store_label)
                page_unavailable = page_is_unavailable(page_text)

                for product in products:
                    product_text, scope = extract_product_context(
                        self.page,
                        product.get("keywords", []),
                        page_text,
                        prefer_modal=self.prefer_product_modal,
                    )
                    parsed = parse_context(product_text, page_text, product.get("keywords", []))
                    screenshot = self._screenshot(address["address_id"], product["product_id"])
                    rows.append(self._build_row(
                        run_id=run_id,
                        address=address,
                        target=target,
                        restaurant=restaurant,
                        product=product,
                        parsed=parsed,
                        resolved_url=resolved_url,
                        extraction_scope=scope,
                        screenshot_path=screenshot,
                        page_unavailable=page_unavailable,
                    ))
            except Exception as exc:
                rows.extend(self._error_rows(run_id, address, target, products, restaurant_target, exc))
        return rows

    def _target_urls(self, target: Dict[str, str]) -> List[str]:
        urls: List[str] = []
        for key in ["store_url", "fallback_urls", "alternate_urls"]:
            value = target.get(key)
            if value:
                urls.extend([item.strip() for item in re.split(r"[|;]", value) if item.strip()])
        seen = set()
        return [url for url in urls if not (url in seen or seen.add(url))]

    def _open_target(self, address: Dict[str, str], target: Dict[str, str]) -> tuple[str, str]:
        urls = self._target_urls(target)
        if not urls:
            raise RuntimeError("No hay URL configurada para la dirección")

        last_error = ""
        last_text = ""
        last_url = ""
        for attempt, url in enumerate(self._bounded_urls(urls), start=1):
            try:
                print(f"[{self.platform_name}] {address['address_id']} intento {attempt}/{self.max_retries}: {url}")
                self.page.goto(url, wait_until="domcontentloaded", timeout=70000)
                self.page.wait_for_timeout(self.delay_ms)
                self._validate_domain()
                self._accept_popups()
                self._validate_domain()
                self._wait_network_quiet()
                self._scroll_menu()
                text = self._body_text()
                last_text = text
                last_url = self.page.url

                if self._bad_page(text):
                    raise RuntimeError("La página cargada no corresponde a un menú público")

                if self.wait_text and self.wait_text.lower() not in text.lower():
                    # Some public pages lazy-load the header or hide it behind locale prompts.
                    # Keep the page if it has enough menu-like text; product-level validation happens later.
                    if len(text.strip()) < 250:
                        raise RuntimeError(f"No se encontró texto esperado: {self.wait_text}")

                self._save_debug(address["address_id"], text)
                return self.page.url, text
            except Exception as exc:
                last_error = str(exc)
                self._save_failure(address["address_id"], attempt, url, last_error)
                try:
                    self.page.goto("about:blank", wait_until="domcontentloaded", timeout=10000)
                except Exception:
                    pass

        if last_text and len(last_text.strip()) >= 250 and not self._bad_page(last_text):
            self._save_debug(address["address_id"], last_text)
            return last_url or urls[0], last_text

        raise RuntimeError(f"Falló navegación después de {self.max_retries} intentos. Último error: {last_error}")

    def _bounded_urls(self, urls: List[str]) -> List[str]:
        candidates: List[str] = []
        while len(candidates) < self.max_retries:
            for url in urls:
                candidates.append(url)
                if len(candidates) >= self.max_retries:
                    break
        return candidates

    def _validate_domain(self) -> None:
        host = urlparse(self.page.url or "").netloc.lower()
        if not any(host_matches(host, domain) for domain in self.allowed_domains):
            raise RuntimeError(f"Dominio inesperado: {self.page.url}")

    def _accept_popups(self) -> None:
        labels = ["Aceptar", "Acepto", "Aceptar todas", "Aceptar cookies", "OK", "Got it", "Ahora no", "Cerrar", "Close"]
        for label in labels:
            try:
                button = self.page.get_by_role("button", name=re.compile(re.escape(label), re.IGNORECASE)).first
                if button.count() > 0 and button.is_visible(timeout=600):
                    button.click(timeout=1000)
                    self.page.wait_for_timeout(300)
            except Exception:
                pass

    def _wait_network_quiet(self) -> None:
        try:
            self.page.wait_for_load_state("networkidle", timeout=9000)
        except Exception:
            pass

    def _scroll_menu(self) -> None:
        for _ in range(7):
            self.page.mouse.wheel(0, 1200)
            self.page.wait_for_timeout(350)
        self.page.mouse.wheel(0, -2200)
        self.page.wait_for_timeout(350)

    def _body_text(self) -> str:
        return self.page.locator("body").inner_text(timeout=12000) or ""

    def _bad_page(self, text: str) -> bool:
        normalized = normalize_text(text)
        facebook_login_markers = ["crear cuenta nueva", "iniciar sesion en facebook"]
        if any(marker in normalized for marker in facebook_login_markers):
            return True

        has_menu_evidence = "mcdon" in normalized and re.search(r"(?:mx\$|\$|mxn)\s*[0-9]", text or "", re.IGNORECASE)
        if has_menu_evidence:
            return False

        # Food platforms often include a plain "Facebook" footer/social link on valid
        # restaurant pages. Treat it as bad only when menu evidence is missing.
        return "mira mas contenido" in normalized and "facebook" in normalized

    def _restaurant_name(self, page_text: str, fallback: str) -> str:
        for line in page_text.splitlines():
            cleaned = line.strip()
            if "mcdonald" in cleaned.lower()[:80]:
                return cleaned[:120]
        return fallback

    def _screenshot(self, address_id: str, product_id: str) -> Optional[str]:
        try:
            slug = self.platform_name.lower().replace(" ", "_")
            path = SCREENSHOTS_DIR / f"{slug}_{address_id}_{product_id}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(path), full_page=True)
            return str(path.relative_to(ROOT_DIR))
        except Exception:
            return None

    def _save_debug(self, address_id: str, text: str) -> None:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        slug = self.platform_name.lower().replace(" ", "_")
        (DEBUG_DIR / f"{slug}_{address_id}_text.txt").write_text(text, encoding="utf-8")
        (DEBUG_DIR / f"{slug}_{address_id}_url.txt").write_text(self.page.url or "", encoding="utf-8")

    def _save_failure(self, address_id: str, attempt: int, url: str, error: str) -> None:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        slug = self.platform_name.lower().replace(" ", "_")
        body = ""
        try:
            body = self._body_text()
        except Exception:
            pass
        payload = f"url={url}\ncurrent_url={self.page.url}\nerror={error}\n\n{body}"
        (DEBUG_DIR / f"{slug}_{address_id}_attempt_{attempt}_failure.txt").write_text(payload, encoding="utf-8")

    def _build_row(
        self,
        run_id: str,
        address: Dict[str, str],
        target: Dict[str, str],
        restaurant: str,
        product: Dict[str, Any],
        parsed: Dict[str, object],
        resolved_url: str,
        extraction_scope: str,
        screenshot_path: Optional[str],
        page_unavailable: bool,
    ) -> ScrapedItem:
        found = parsed.get("matched_product") is not None and parsed.get("item_price") is not None and not page_unavailable
        availability = "unavailable" if page_unavailable else ("available" if found else "not_found")
        status = "success" if found else "partial"
        error_message = None if found else "Producto no encontrado o precio no visible en menú público"
        if page_unavailable:
            error_message = "Tienda/página no disponible en el momento de scraping"

        return ScrapedItem(
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            platform=self.platform_name,
            address_id=address["address_id"],
            address=address["address"],
            city=address["city"],
            zone_type=address["zone_type"],
            store_label=target.get("store_label") or target.get("preferred_store_keyword") or restaurant,
            source_url=resolved_url,
            restaurant=restaurant,
            product_id=product["product_id"],
            product_name=product["display_name"],
            matched_product=parsed.get("matched_product") if not page_unavailable else None,
            item_price=parsed.get("item_price") if not page_unavailable else None,
            delivery_fee=parsed.get("delivery_fee") if not page_unavailable else None,
            service_fee=parsed.get("service_fee") if not page_unavailable else None,
            observed_total=parsed.get("observed_total") if not page_unavailable else None,
            eta_min=parsed.get("eta_min") if not page_unavailable else None,
            eta_max=parsed.get("eta_max") if not page_unavailable else None,
            discount_text=parsed.get("discount_text"),
            availability=availability,
            extraction_scope=extraction_scope,
            evidence_text=parsed.get("evidence_text"),
            screenshot_path=screenshot_path,
            status=status,
            error_message=error_message,
        )

    def _missing_target_rows(self, run_id: str, address: Dict[str, str], products: List[Dict[str, Any]], restaurant: str) -> List[ScrapedItem]:
        return [self._blank_row(run_id, address, {}, restaurant, product, "error", "No hay target configurado") for product in products]

    def _error_rows(self, run_id: str, address: Dict[str, str], target: Dict[str, str], products: List[Dict[str, Any]], restaurant: str, exc: Exception) -> List[ScrapedItem]:
        return [self._blank_row(run_id, address, target, restaurant, product, "error", str(exc)) for product in products]

    def _blank_row(self, run_id: str, address: Dict[str, str], target: Dict[str, str], restaurant: str, product: Dict[str, Any], status: str, error: str) -> ScrapedItem:
        return ScrapedItem(
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            platform=self.platform_name,
            address_id=address["address_id"],
            address=address["address"],
            city=address["city"],
            zone_type=address["zone_type"],
            store_label=target.get("store_label") or target.get("preferred_store_keyword") or restaurant,
            source_url=target.get("store_url", ""),
            restaurant=restaurant,
            product_id=product["product_id"],
            product_name=product["display_name"],
            matched_product=None,
            item_price=None,
            delivery_fee=None,
            service_fee=None,
            observed_total=None,
            eta_min=None,
            eta_max=None,
            discount_text=None,
            availability="unknown",
            extraction_scope="not_collected",
            evidence_text=None,
            screenshot_path=None,
            status=status,
            error_message=error,
        )
