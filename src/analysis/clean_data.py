from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

import pandas as pd

from src.paths import PROCESSED_DIR, RAW_DIR, project_path


def latest_raw_file() -> Path:
    files = sorted(RAW_DIR.glob("competitive_scraping_*.csv"))
    if not files:
        sample = RAW_DIR / "sample_competitive_scraping.csv"
        if sample.exists():
            return sample
        raise FileNotFoundError("No se encontró CSV en data/raw")
    return max(files, key=lambda path: path.stat().st_mtime)


def to_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def normalize_unavailable(df: pd.DataFrame) -> pd.DataFrame:
    if "error_message" not in df.columns:
        df["error_message"] = pd.NA
    msg = df["error_message"].fillna("").astype(str).str.lower()
    mask = msg.str.contains("unavailable|no disponible|not available|closed|cerrado", regex=True)
    df.loc[mask, "availability"] = "unavailable"
    df.loc[mask & df["status"].eq("error"), "status"] = "partial"
    return df


def remove_unreliable_zero_fees(df: pd.DataFrame) -> pd.DataFrame:
    promo = df.get("discount_text", pd.Series([""] * len(df), index=df.index)).fillna("").astype(str).str.lower()
    free_delivery_text = promo.str.contains("envío gratis|envio gratis|free delivery", regex=True)
    zero_without_checkout_context = (
        df["delivery_fee"].fillna(-1).eq(0)
        & df["service_fee"].isna()
        & df["observed_total"].isna()
    )
    df.loc[free_delivery_text | zero_without_checkout_context, "delivery_fee"] = pd.NA
    return df


def clean(input_path: Optional[str] = None) -> pd.DataFrame:
    path = Path(input_path) if input_path else latest_raw_file()
    if not path.is_absolute():
        path = project_path(path)

    df = pd.read_csv(path)

    for col in ["availability", "status", "discount_text", "address"]:
        if col not in df.columns:
            df[col] = pd.NA
    for col in ["item_price", "delivery_fee", "service_fee", "observed_total", "final_total", "eta_min", "eta_max"]:
        if col not in df.columns:
            df[col] = pd.NA
        df[col] = to_number(df[col])

    if df["observed_total"].isna().all() and df["final_total"].notna().any():
        df["observed_total"] = df["final_total"]

    df = normalize_unavailable(df)

    df.loc[~df["item_price"].between(20, 450, inclusive="both"), "item_price"] = pd.NA
    df.loc[~df["delivery_fee"].between(0, 120, inclusive="both"), "delivery_fee"] = pd.NA
    df.loc[~df["service_fee"].between(0, 120, inclusive="both"), "service_fee"] = pd.NA
    df.loc[~df["observed_total"].between(20, 900, inclusive="both"), "observed_total"] = pd.NA

    df = remove_unreliable_zero_fees(df)

    checkout_components = df["item_price"].notna() & df["delivery_fee"].notna() & df["service_fee"].notna()
    df.loc[~checkout_components, "observed_total"] = pd.NA

    df["address_label"] = df["address"].fillna(df["address_id"].astype(str))
    df["is_available"] = df["availability"].eq("available")
    df["has_valid_price"] = df["item_price"].notna()
    df["eta_avg"] = df[["eta_min", "eta_max"]].mean(axis=1)
    df.loc[~df["eta_avg"].between(1, 180, inclusive="both"), "eta_avg"] = pd.NA
    df["has_eta"] = df["eta_avg"].notna()
    df["has_delivery_fee"] = df["delivery_fee"].notna()
    df["has_service_fee"] = df["service_fee"].notna()
    df["has_checkout_total"] = df["observed_total"].notna()
    df["has_discount"] = df["discount_text"].fillna("").astype(str).str.strip().ne("")
    df["valid_for_price_analysis"] = df["is_available"] & df["has_valid_price"] & df["status"].isin(["success", "partial"])

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    output = PROCESSED_DIR / "competitive_clean.csv"
    df.to_csv(output, index=False)
    print(f"[DONE] {output} ({len(df)} filas)")
    return df


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=None)
    args = parser.parse_args()
    clean(args.input)


if __name__ == "__main__":
    main()
