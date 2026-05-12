import pandas as pd

from src.analysis.clean_data import remove_unreliable_zero_fees
from src.analysis.generate_comparisons import build_rappi_gap


def test_rappi_gap_excludes_rappi_as_competitor():
    df = pd.DataFrame([
        {"platform": "Rappi", "address_id": "A", "address_label": "Dir", "zone_type": "z", "product_id": "p", "product_name": "P", "availability": "available", "item_price": 100, "has_discount": False, "eta_avg": None},
        {"platform": "Uber Eats", "address_id": "A", "address_label": "Dir", "zone_type": "z", "product_id": "p", "product_name": "P", "availability": "available", "item_price": 90, "has_discount": False, "eta_avg": None},
    ])
    gap = build_rappi_gap(df)
    assert set(gap["platform"]) == {"Uber Eats"}
    assert gap.iloc[0]["gap_vs_rappi_abs"] == -10


def test_cleaning_removes_zero_fee_without_checkout_evidence():
    df = pd.DataFrame(
        [
            {"delivery_fee": 0.0, "service_fee": pd.NA, "observed_total": pd.NA, "discount_text": "Envio gratis"},
            {"delivery_fee": 0.0, "service_fee": 8.0, "observed_total": 108.0, "discount_text": pd.NA},
        ]
    )

    cleaned = remove_unreliable_zero_fees(df)

    assert pd.isna(cleaned.iloc[0]["delivery_fee"])
    assert cleaned.iloc[1]["delivery_fee"] == 0.0
