from __future__ import annotations

import re
import unicodedata
from typing import Dict, Iterable, List, Optional, Tuple

# The pages use multiple money renderings depending on platform and locale:
# $145, $145.00, MXN 145.00, MXN14500, MXN1740. The latter means 17.40.
MONEY_PATTERN = re.compile(r"(?<!\+)(?:MX\$|MXN|\$)[ \t]*([0-9][0-9., \t]{0,8})", re.IGNORECASE)
ETA_PATTERN = re.compile(r"(?:(\d{1,3})\s*(?:-|\u2013|a)\s*)?(\d{1,3})\s*(?:min|mins|minutos|minutes)", re.IGNORECASE)
DISCOUNT_PATTERN = re.compile(r"-\s*\d{1,2}%|\d{1,2}%\s*(?:off|descuento|dto)", re.IGNORECASE)

PROMO_TERMS = [
    "descuento", "promo", "promociÃ³n", "promocion", "oferta", "cupÃ³n", "cupon",
    "%", "off", "envÃ­o gratis", "envio gratis", "free delivery", "gratis",
]

UNAVAILABLE_TERMS = [
    "no disponible", "no estÃ¡ disponible", "no esta disponible", "currently unavailable",
    "not available", "not accepting orders", "no acepta pedidos", "cerrado", "closed",
    "temporarily unavailable", "restaurant is unavailable", "not accepting orders right now",
]

DELIVERY_FEE_TERMS = [
    "delivery fee", "costo de envÃ­o", "costo de envio", "tarifa de entrega",
    "cargo de envÃ­o", "cargo de envio", "shipping fee", "envÃ­o", "envio",
]

SERVICE_FEE_TERMS = [
    "tarifa de servicio", "service fee", "cargo por servicio", "comisiÃ³n de servicio", "comision de servicio",
]

NOISY_PRODUCT_TERMS = [
    "home office", "paquete familiar", "familia", "consentidos", "exclusivo",
    "mundialistas", "cajita", "papas", "refresco", "para todos",
]


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[^0-9a-zA-Z]+", " ", value)
    return re.sub(r"\s+", " ", value).strip().lower()


def split_lines(text: str) -> List[str]:
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def parse_money(value: str) -> Optional[float]:
    raw = str(value or "").strip()
    if not raw:
        return None

    raw = raw.replace(" ", "")

    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", ".")

    if raw.isdigit():
        # Some sites render cents without separators: MXN1740 -> 17.40, $14500 -> 145.00.
        if len(raw) in (4, 5):
            return round(int(raw) / 100, 2)
        return float(raw)

    try:
        return round(float(raw), 2)
    except Exception:
        return None


def money_values(text: str) -> List[float]:
    values: List[float] = []
    for match in MONEY_PATTERN.finditer(text or ""):
        prefix = (text or "")[: match.start()].rstrip()
        if prefix.endswith("+"):
            continue
        value = parse_money(match.group(1))
        if value is not None:
            values.append(value)
    return values


def valid_item_price(value: Optional[float]) -> bool:
    return value is not None and 20 <= float(value) <= 450


def valid_fee(value: Optional[float]) -> bool:
    return value is not None and 0 <= float(value) <= 120


def page_is_unavailable(text: str) -> bool:
    normalized = normalize_text(text)
    return any(normalize_text(term) in normalized for term in UNAVAILABLE_TERMS)


def extract_eta(text: str) -> Tuple[Optional[int], Optional[int]]:
    match = ETA_PATTERN.search(text or "")
    if not match:
        return None, None
    low = int(match.group(1)) if match.group(1) else int(match.group(2))
    high = int(match.group(2))
    if 1 <= low <= high <= 180:
        return low, high
    return None, None


def extract_promotions(text: str, max_items: int = 5) -> Optional[str]:
    normalized_terms = [normalize_text(term) for term in PROMO_TERMS]
    promos: List[str] = []
    for line in split_lines(text):
        line_norm = normalize_text(line)
        if DISCOUNT_PATTERN.search(line) or any(term in line_norm for term in normalized_terms):
            if 2 <= len(line) <= 160 and line not in promos:
                promos.append(line)
        if len(promos) >= max_items:
            break
    return " | ".join(promos) if promos else None


def _first_money_near_terms(text: str, terms: Iterable[str]) -> Optional[float]:
    lines = split_lines(text)
    terms_norm = [normalize_text(term) for term in terms]
    for idx, line in enumerate(lines):
        line_norm = normalize_text(line)
        if not any(term in line_norm for term in terms_norm):
            continue
        nearby = "\n".join(lines[max(0, idx - 1): idx + 4])
        candidates = [value for value in money_values(nearby) if valid_fee(value)]
        if candidates:
            return candidates[0]
    return None



def extract_service_fee(text: str) -> Optional[float]:
    return _first_money_near_terms(text, SERVICE_FEE_TERMS)


def extract_delivery_fee(text: str) -> Optional[float]:
    value = _first_money_near_terms(text, DELIVERY_FEE_TERMS)
    if value is not None:
        return value

    lines = split_lines(text)
    delivery_terms = [normalize_text(term) for term in DELIVERY_FEE_TERMS]
    free_terms = ["gratis", "free"]
    promo_terms = ["promo", "promocion", "descuento", "cupon", "off"]
    for idx, line in enumerate(lines):
        nearby = "\n".join(lines[max(0, idx - 1): idx + 4])
        nearby_norm = normalize_text(nearby)
        if any(term in nearby_norm for term in promo_terms):
            continue
        if any(term in nearby_norm for term in delivery_terms) and any(term in nearby_norm for term in free_terms):
            return 0.0
    return None


def score_product_context(context: str, keyword: str) -> int:
    context_norm = normalize_text(context)
    keyword_norm = normalize_text(keyword)
    score = 0
    if keyword_norm in context_norm:
        score += 80
    if MONEY_PATTERN.search(context):
        score += 30
    if len(context_norm) <= 700:
        score += 15
    combo_terms = ["mctr", "combo", "paquete"]
    keyword_is_combo = any(term in keyword_norm for term in combo_terms)
    if not keyword_is_combo and any(term in context_norm for term in combo_terms):
        score -= 40
    if any(term in context_norm for term in NOISY_PRODUCT_TERMS):
        score -= 20
    return score


def extract_product_from_text(text: str, keywords: List[str]) -> Dict[str, object]:
    lines = split_lines(text)
    candidates: List[Tuple[int, int, str, Optional[float], str]] = []

    for idx, line in enumerate(lines):
        line_norm = normalize_text(line)
        for keyword in keywords:
            keyword_norm = normalize_text(keyword)
            if not keyword_norm or keyword_norm not in line_norm:
                continue
            combo_terms = ["mctr", "combo", "paquete"]
            keyword_is_combo = any(term in keyword_norm for term in combo_terms)
            line_is_combo = any(term in line_norm for term in combo_terms)
            if line_is_combo and not keyword_is_combo:
                continue
            if not keyword_is_combo and ("+" in line or any(term in line_norm for term in NOISY_PRODUCT_TERMS)):
                continue
            window = "\n".join(lines[idx: idx + 10])
            prices = [value for value in money_values(window) if valid_item_price(value)]
            price = prices[0] if prices else None
            score = score_product_context(window, keyword)
            if price is not None:
                candidates.append((score, -idx, keyword, price, window))

    if not candidates:
        return {"matched_product": None, "item_price": None, "evidence_text": None}

    candidates.sort(reverse=True)
    _, _, keyword, price, evidence = candidates[0]
    return {"matched_product": keyword, "item_price": price, "evidence_text": evidence}


def parse_context(product_context: str, page_context: str, product_keywords: List[str]) -> Dict[str, object]:
    product = extract_product_from_text(product_context, product_keywords)
    eta_min, eta_max = extract_eta(page_context)
    delivery_fee = extract_delivery_fee(page_context)
    service_fee = extract_service_fee(page_context)
    discount_text = extract_promotions(page_context)

    item_price = product.get("item_price")
    if not valid_item_price(item_price):
        item_price = None
    if not valid_fee(delivery_fee):
        delivery_fee = None
    if not valid_fee(service_fee):
        service_fee = None

    observed_total = None
    if item_price is not None and delivery_fee is not None and service_fee is not None:
        observed_total = round(float(item_price) + float(delivery_fee) + float(service_fee), 2)

    return {
        "matched_product": product.get("matched_product"),
        "item_price": item_price,
        "delivery_fee": delivery_fee,
        "service_fee": service_fee,
        "observed_total": observed_total,
        "eta_min": eta_min,
        "eta_max": eta_max,
        "discount_text": discount_text,
        "evidence_text": product.get("evidence_text"),
        "page_unavailable": page_is_unavailable(page_context),
    }
