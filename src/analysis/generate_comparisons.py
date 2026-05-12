from __future__ import annotations

import pandas as pd

from src.paths import PROCESSED_DIR


def load_clean() -> pd.DataFrame:
    path = PROCESSED_DIR / "competitive_clean.csv"
    if not path.exists():
        raise FileNotFoundError("Ejecutá primero: python -m src.analysis.clean_data")
    return pd.read_csv(path)


def pct(series: pd.Series) -> float:
    return round(float(series.fillna(False).mean() * 100), 1) if len(series) else 0.0


def available_with_price(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["availability"].eq("available") & df["item_price"].notna()].copy()


def ensure_metric_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for column in ["eta_avg", "delivery_fee", "service_fee", "observed_total"]:
        if column not in df.columns:
            df[column] = pd.NA
    for column in ["has_eta", "has_delivery_fee", "has_service_fee", "has_checkout_total"]:
        if column not in df.columns:
            df[column] = False
    return df


def build_quality(df: pd.DataFrame) -> pd.DataFrame:
    df = ensure_metric_columns(df)
    return (
        df.groupby("platform", as_index=False)
        .agg(
            registros=("platform", "count"),
            disponibles=("is_available", "sum"),
            no_disponibles=("availability", lambda s: s.eq("unavailable").sum()),
            productos_con_precio=("has_valid_price", "sum"),
            disponibilidad_pct=("is_available", pct),
            precio_valido_pct=("has_valid_price", pct),
            eta_pct=("has_eta", pct),
            delivery_fee_pct=("has_delivery_fee", pct),
            service_fee_pct=("has_service_fee", pct),
            checkout_total_pct=("has_checkout_total", pct),
            eta_promedio=("eta_avg", "mean"),
            delivery_fee_promedio=("delivery_fee", "mean"),
            service_fee_promedio=("service_fee", "mean"),
            checkout_total_promedio=("observed_total", "mean"),
        )
        .round(2)
    )


def build_product_summary(df: pd.DataFrame) -> pd.DataFrame:
    data = available_with_price(ensure_metric_columns(df))
    return (
        data.groupby(["product_id", "product_name", "platform"], as_index=False)
        .agg(
            registros=("item_price", "count"),
            precio_promedio=("item_price", "mean"),
            precio_min=("item_price", "min"),
            precio_max=("item_price", "max"),
            promo_pct=("has_discount", pct),
            eta_promedio=("eta_avg", "mean"),
            delivery_fee_promedio=("delivery_fee", "mean"),
            service_fee_promedio=("service_fee", "mean"),
            checkout_total_promedio=("observed_total", "mean"),
            direcciones=("address_id", "nunique"),
        )
        .round(2)
    )


def build_address_comparison(df: pd.DataFrame) -> pd.DataFrame:
    data = available_with_price(ensure_metric_columns(df))
    grouped = (
        data.groupby(["address_id", "address_label", "zone_type", "product_id", "product_name", "platform"], as_index=False)
        .agg(
            item_price=("item_price", "mean"),
            has_discount=("has_discount", "max"),
            eta_avg=("eta_avg", "mean"),
            delivery_fee=("delivery_fee", "mean"),
            service_fee=("service_fee", "mean"),
            observed_total=("observed_total", "mean"),
        )
    )
    grouped["price_rank"] = grouped.groupby(["address_id", "product_id"])["item_price"].rank(method="min")
    return grouped.sort_values(["product_id", "address_id", "price_rank", "platform"]).round(2)


def build_rappi_gap(df: pd.DataFrame) -> pd.DataFrame:
    comp = build_address_comparison(df)
    rappi = comp[comp["platform"].eq("Rappi")][["address_id", "product_id", "item_price"]].rename(columns={"item_price": "rappi_item_price"})
    competitors = comp[~comp["platform"].eq("Rappi")].merge(rappi, on=["address_id", "product_id"], how="left")
    competitors["gap_vs_rappi_abs"] = competitors["item_price"] - competitors["rappi_item_price"]
    competitors["gap_vs_rappi_pct"] = competitors.apply(
        lambda r: (r["gap_vs_rappi_abs"] / r["rappi_item_price"] * 100) if pd.notna(r["rappi_item_price"]) and r["rappi_item_price"] else pd.NA,
        axis=1,
    )
    return competitors.round(2).sort_values(["product_id", "address_id", "gap_vs_rappi_pct"])


def build_winners(df: pd.DataFrame) -> pd.DataFrame:
    comp = build_address_comparison(df)
    rows = []
    for keys, group in comp.groupby(["address_id", "product_id"]):
        ordered = group.sort_values("item_price")
        winner = ordered.iloc[0]
        rappi_row = group[group["platform"].eq("Rappi")]
        rows.append({
            "address_id": keys[0],
            "address_label": winner["address_label"],
            "zone_type": winner["zone_type"],
            "product_id": keys[1],
            "product_name": winner["product_name"],
            "plataforma_mas_barata": winner["platform"],
            "precio_mas_bajo": winner["item_price"],
            "rappi_rank_precio": rappi_row["price_rank"].iloc[0] if not rappi_row.empty else pd.NA,
            "plataformas_comparadas": group["platform"].nunique(),
        })
    return pd.DataFrame(rows).round(2)


def main() -> None:
    df = load_clean()
    outputs = {
        "data_quality_summary.csv": build_quality(df),
        "product_platform_summary.csv": build_product_summary(df),
        "address_product_comparison.csv": build_address_comparison(df),
        "rappi_vs_competitors.csv": build_rappi_gap(df),
        "winners_by_address_product.csv": build_winners(df),
    }
    for name, frame in outputs.items():
        path = PROCESSED_DIR / name
        frame.to_csv(path, index=False)
        print(f"[DONE] {path} ({len(frame)} filas)")


if __name__ == "__main__":
    main()
