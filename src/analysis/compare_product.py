from __future__ import annotations

import argparse

import pandas as pd

from src.paths import PROCESSED_DIR, REPORTS_DIR


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--product", required=True)
    args = parser.parse_args()

    product_summary = pd.read_csv(PROCESSED_DIR / "product_platform_summary.csv")
    address_comparison = pd.read_csv(PROCESSED_DIR / "address_product_comparison.csv")
    gaps = pd.read_csv(PROCESSED_DIR / "rappi_vs_competitors.csv")

    product_id = args.product
    summary = product_summary[product_summary["product_id"].eq(product_id)]
    detail = address_comparison[address_comparison["product_id"].eq(product_id)]
    product_gaps = gaps[gaps["product_id"].eq(product_id)]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(PROCESSED_DIR / f"product_summary_{product_id}.csv", index=False)
    detail.to_csv(PROCESSED_DIR / f"product_detail_{product_id}.csv", index=False)
    product_gaps.to_csv(PROCESSED_DIR / f"product_rappi_gap_{product_id}.csv", index=False)

    lines = [f"# Comparación específica: {product_id}", ""]
    if not summary.empty:
        lines += ["## Precio promedio por plataforma", summary.to_markdown(index=False), ""]
    if not product_gaps.empty:
        lines += ["## Competidores vs Rappi", product_gaps.to_markdown(index=False), ""]
    (REPORTS_DIR / f"product_comparison_{product_id}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[DONE] reports/product_comparison_{product_id}.md")


if __name__ == "__main__":
    main()
