from __future__ import annotations

import re
from typing import List, Optional

from playwright.sync_api import Page

from src.services.text_parser import extract_product_from_text, normalize_text


def _regex_from_keywords(keywords: List[str]) -> re.Pattern:
    cleaned = [re.escape(k.strip()) for k in keywords if k and k.strip()]
    if not cleaned:
        cleaned = ["Big Mac"]
    return re.compile("|".join(cleaned), re.IGNORECASE)


def _has_money(text: Optional[str]) -> bool:
    if not text:
        return False
    for match in re.finditer(r"(?:MX\$|\$|MXN\s*)\s*[0-9]", text, re.IGNORECASE):
        if not text[: match.start()].rstrip().endswith("+"):
            return True
    return False


def _has_keyword(text: Optional[str], keywords: List[str]) -> bool:
    text_norm = normalize_text(text or "")
    return any(normalize_text(keyword) in text_norm for keyword in keywords if keyword)


def _has_product_price(text: Optional[str], keywords: List[str]) -> bool:
    if not text:
        return False
    return extract_product_from_text(text, keywords).get("item_price") is not None


def extract_product_context(page: Page, keywords: List[str], fallback_text: str, prefer_modal: bool = True) -> tuple[str, str]:
    """Return the best product-level text available.

    Order of preference:
    1) click best product card and capture modal/dialog text;
    2) extract the product card/container text from DOM;
    3) fallback to full visible page text.
    """
    card_text = _extract_card_text_from_dom(page, keywords)
    if not prefer_modal and _has_product_price(card_text, keywords) and not _likely_variant_mismatch(card_text, keywords):
        return card_text or fallback_text, "product_card"

    modal_text = _extract_modal_text_from_best_card(page, keywords) if prefer_modal else None
    if _has_product_price(modal_text, keywords) and not _likely_variant_mismatch(modal_text, keywords):
        return modal_text or fallback_text, "product_modal"

    if _has_product_price(card_text, keywords) and not _likely_variant_mismatch(card_text, keywords):
        return card_text or fallback_text, "product_card"

    if modal_text and _has_keyword(modal_text, keywords) and not _likely_variant_mismatch(modal_text, keywords):
        return modal_text, "product_modal_no_price"
    if card_text and _has_keyword(card_text, keywords) and not _likely_variant_mismatch(card_text, keywords):
        return card_text, "product_card_no_price"
    return fallback_text, "page_text_fallback"


def _likely_variant_mismatch(text: Optional[str], keywords: List[str]) -> bool:
    if not text:
        return False

    keyword_norms = [normalize_text(keyword) for keyword in keywords if keyword]
    if any(any(term in keyword for term in ["mctrio", "combo"]) for keyword in keyword_norms):
        return False

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = normalize_text(" ".join(lines[:3]))
    has_exact_line = any(normalize_text(line) in keyword_norms for line in lines[:8])
    noisy_terms = ["mctrio", "combo", "paquete", "home office", "duo", "exclusivo", "para compartir"]
    return not has_exact_line and any(term in title for term in noisy_terms)


def _extract_card_text_from_dom(page: Page, keywords: List[str]) -> Optional[str]:
    try:
        return page.evaluate(
            r"""
            (keywords) => {
              const money = /(MX\$|\$|MXN\s*)\s*[0-9][0-9.,\s]{0,8}/i;
              const normalize = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
              const normalizedKeywords = keywords.map(normalize).filter(Boolean);
              const nodes = Array.from(document.querySelectorAll('body *'));
              const candidates = [];

              for (const node of nodes) {
                const base = (node.innerText || '').trim();
                if (!base || base.length > 320) continue;
                const normalized = normalize(base);
                if (!normalizedKeywords.some(k => normalized.includes(k))) continue;

                let parent = node;
                for (let depth = 0; depth < 8 && parent; depth++) {
                  const text = (parent.innerText || '').trim();
                  if (text && text.length >= base.length && text.length <= 1500 && money.test(text)) {
                    const compact = text.replace(/\s+/g, ' ').trim();
                    let score = 120 - Math.abs(compact.length - 260) / 18;
                    if (/agregar|añadir|add|personaliza|customize/i.test(compact)) score += 12;
                    if (/combo|mctr/i.test(compact) && normalizedKeywords.length === 1 && normalizedKeywords[0] === 'big mac') score -= 40;
                    candidates.push({ text: compact, score });
                  }
                  parent = parent.parentElement;
                }
              }
              candidates.sort((a, b) => b.score - a.score);
              return candidates.length ? candidates[0].text : null;
            }
            """,
            keywords,
        ) or None
    except Exception:
        return None


def _extract_modal_text_from_best_card(page: Page, keywords: List[str]) -> Optional[str]:
    # First identify the best product card/container using DOM text. Then click the
    # element closest to that card so platforms that expose product modals reveal
    # the exact item price/options.
    try:
        handle = page.evaluate_handle(
            r"""
            (keywords) => {
              const money = /(MX\$|\$|MXN\s*)\s*[0-9][0-9.,\s]{0,8}/i;
              const normalize = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
              const normalizedKeywords = keywords.map(normalize).filter(Boolean);
              const nodes = Array.from(document.querySelectorAll('button, a, [role="button"], div, li, article, section'));
              const candidates = [];

              for (const node of nodes) {
                const text = (node.innerText || '').trim();
                if (!text || text.length > 1500) continue;
                const normalized = normalize(text);
                if (!normalizedKeywords.some(k => normalized.includes(k))) continue;
                if (!money.test(text)) continue;
                let score = 100 - Math.abs(text.length - 260) / 20;
                if (node.matches('button, a, [role="button"]')) score += 20;
                if (/combo|mctr/i.test(text) && normalizedKeywords.length === 1 && normalizedKeywords[0] === 'big mac') score -= 40;
                candidates.push({ node, score });
              }
              candidates.sort((a, b) => b.score - a.score);
              return candidates.length ? candidates[0].node : null;
            }
            """,
            keywords,
        )
        element = handle.as_element()
        if not element:
            return _extract_modal_text_by_text_locator(page, keywords)

        element.scroll_into_view_if_needed(timeout=3500)
        page.wait_for_timeout(250)
        element.click(timeout=3500)
        page.wait_for_timeout(1000)
        return _read_dialog_or_body_and_close(page)
    except Exception:
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return _extract_modal_text_by_text_locator(page, keywords)


def _extract_modal_text_by_text_locator(page: Page, keywords: List[str]) -> Optional[str]:
    keyword_regex = _regex_from_keywords(keywords)
    try:
        locators = page.get_by_text(keyword_regex)
        count = min(locators.count(), 10)
        for index in range(count):
            locator = locators.nth(index)
            try:
                locator.scroll_into_view_if_needed(timeout=2500)
                page.wait_for_timeout(200)
                locator.click(timeout=3000)
                page.wait_for_timeout(900)
                text = _read_dialog_or_body_and_close(page)
                if text:
                    return text
            except Exception:
                try:
                    page.keyboard.press("Escape")
                except Exception:
                    pass
                continue
        return None
    except Exception:
        return None


def _read_dialog_or_body_and_close(page: Page) -> Optional[str]:
    text = None
    try:
        dialog = page.locator('[role="dialog"]').first
        if dialog.count() > 0 and dialog.is_visible(timeout=1600):
            text = dialog.inner_text(timeout=4000)
        else:
            text = page.locator("body").inner_text(timeout=4000)
    except Exception:
        text = None

    for action in [lambda: page.keyboard.press("Escape")]:
        try:
            action()
            page.wait_for_timeout(250)
        except Exception:
            pass
    return text if text and len(text.strip()) > 0 else None
