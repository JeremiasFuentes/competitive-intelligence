from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from src.paths import CHARTS_DIR, PROCESSED_DIR


def save_bar(df: pd.DataFrame, x: str, y: str, title: str, filename: str) -> None:
    if df.empty:
        return
    fig, ax = plt.subplots(figsize=(9, 5))
    df.plot(kind="bar", x=x, y=y, ax=ax, legend=False)
    ax.set_title(title)
    ax.set_xlabel("")
    ax.set_ylabel(y)
    fig.tight_layout()
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS_DIR / filename, dpi=140)
    plt.close(fig)


def main() -> None:
    product_path = PROCESSED_DIR / "product_platform_summary.csv"
    quality_path = PROCESSED_DIR / "data_quality_summary.csv"
    if not product_path.exists() or not quality_path.exists():
        raise FileNotFoundError("Ejecutá generate_comparisons primero")

    product = pd.read_csv(product_path)
    quality = pd.read_csv(quality_path)

    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    active_product_chart_names = {f"precio_{product_id}.png" for product_id in product["product_id"].dropna().unique()}
    for stale_chart in CHARTS_DIR.glob("precio_*.png"):
        if stale_chart.name not in active_product_chart_names and stale_chart.name != "precio_promedio_plataforma.png":
            stale_chart.unlink()

    platform_price = product.groupby("platform", as_index=False)["precio_promedio"].mean().sort_values("precio_promedio")
    save_bar(platform_price, "platform", "precio_promedio", "Precio promedio por plataforma", "precio_promedio_plataforma.png")

    for product_id, group in product.groupby("product_id"):
        chart = group.sort_values("precio_promedio")
        save_bar(chart, "platform", "precio_promedio", f"Precio promedio - {chart['product_name'].iloc[0]}", f"precio_{product_id}.png")

    availability = quality[["platform", "disponibilidad_pct"]].sort_values("disponibilidad_pct")
    save_bar(availability, "platform", "disponibilidad_pct", "Disponibilidad por plataforma", "disponibilidad_plataforma.png")
    print(f"[DONE] gráficos en {CHARTS_DIR}")


if __name__ == "__main__":
    main()
