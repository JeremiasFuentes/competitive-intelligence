from src.services.text_parser import extract_product_from_text, extract_eta, extract_delivery_fee
from src.scrapers.product_context import _likely_variant_mismatch
from src.scrapers.menu_page_scraper import MenuPageScraper


def test_extract_product_price_from_card_context():
    text = "Big Mac\nHamburguesa clásica\n$92.00"
    result = extract_product_from_text(text, ["Big Mac"])
    assert result["matched_product"] == "Big Mac"
    assert result["item_price"] == 92.0


def test_eta_range():
    assert extract_eta("Entrega en 25-35 min") == (25, 35)


def test_delivery_fee_accepts_visible_free_delivery():
    assert extract_delivery_fee("Envio\nGratis\n(nuevos usuarios)") == 0.0


def test_delivery_fee_requires_explicit_money():
    assert extract_delivery_fee("Envío gratis por promoción") is None
    assert extract_delivery_fee("Costo de envío $29.00") == 29.0


def test_money_without_decimal_separator_is_parsed_as_cents():
    assert extract_delivery_fee("Delivery fee MXN1740") == 17.4


def test_item_price_without_decimal_separator_is_parsed_as_cents():
    text = "Big Mac\nMXN14500"
    result = extract_product_from_text(text, ["Big Mac"])
    assert result["item_price"] == 145.0


def test_extracts_uber_eats_menu_line_with_rating_noise():
    text = "Artículos destacados\nMcNuggets de Pollo 10 pzas\n$155.00 • 91% (350)\nMcTrio mediano McNuggets 10 pzas\n$179.00 • 93% (158)"
    result = extract_product_from_text(text, ["McTrio mediano McNuggets 10 pzas"])
    assert result["matched_product"] == "McTrio mediano McNuggets 10 pzas"
    assert result["item_price"] == 179.0


def test_money_does_not_consume_next_line_digits():
    text = "McNuggets de Pollo 10 pzas\nMX$135.00\n10 Nuggets de pechuga\nMcPollo\nMX$89.00"
    result = extract_product_from_text(text, ["McNuggets de Pollo 10 pzas"])
    assert result["item_price"] == 135.0


def test_quarter_pounder_avoids_mctrio_when_plain_product_exists():
    text = (
        "McTrÃ­o mediano Cuarto de Libra con Queso\n"
        "$159.00\n"
        "A la Carta\n"
        "Cuarto de Libra con Queso\n"
        "$135.00"
    )
    result = extract_product_from_text(text, ["Cuarto de Libra con Queso", "Cuarto de Libra"])
    assert result["item_price"] == 135.0


def test_addon_prices_are_not_item_prices():
    text = "Extra Big Mac\nExtra: Pepinillo\n+$10.00\nExtra: Carne\n+ $25.00\nPersonalizar Big Mac"
    result = extract_product_from_text(text, ["Big Mac"])
    assert result["matched_product"] is None
    assert result["item_price"] is None


def test_big_mac_avoids_bundle_when_plain_product_exists_later():
    text = (
        "Home Office con Big Mac\n"
        "Big Mac + Papas Medianas\n"
        "$229.00\n"
        "A la Carta\n"
        "Big Mac\n"
        "$145.00"
    )
    result = extract_product_from_text(text, ["Big Mac", "big mac"])
    assert result["item_price"] == 145.0


def test_big_mac_does_not_accept_combo_modal_context():
    text = "McTrío mediano Big Mac\n$149.00\nIncluye papas y refresco"
    assert _likely_variant_mismatch(text, ["big mac", "Big Mac"]) is True


def test_combo_big_mac_accepts_combo_modal_context():
    text = "McTrío mediano Big Mac\n$149.00\nIncluye papas y refresco"
    assert _likely_variant_mismatch(text, ["McTrío mediano Big Mac", "combo big mac"]) is False


def test_uber_footer_facebook_link_is_not_bad_page():
    scraper = MenuPageScraper(
        page=None,
        platform_name="Uber Eats",
        target_config="uber_eats_store_targets.csv",
        allowed_domains=["ubereats.com"],
    )
    text = "McDonald's (Polanco)\nArtículos destacados\nBig Mac\n$145.00\nFacebook"
    assert scraper._bad_page(text) is False


def test_facebook_login_page_is_bad_page():
    scraper = MenuPageScraper(
        page=None,
        platform_name="Uber Eats",
        target_config="uber_eats_store_targets.csv",
        allowed_domains=["ubereats.com"],
    )
    assert scraper._bad_page("Facebook\nCrear cuenta nueva\nIniciar sesión en Facebook") is True
