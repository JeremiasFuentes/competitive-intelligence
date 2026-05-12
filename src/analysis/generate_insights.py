from __future__ import annotations

import pandas as pd

from src.paths import PROCESSED_DIR, REPORTS_DIR


def read_csv(name: str) -> pd.DataFrame:
    path = PROCESSED_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Falta {path}. Ejecutá generate_comparisons primero.")
    return pd.read_csv(path)


def main() -> None:
    quality = read_csv("data_quality_summary.csv")
    product = read_csv("product_platform_summary.csv")
    gaps = read_csv("rappi_vs_competitors.csv")
    winners = read_csv("winners_by_address_product.csv")

    lines = ["# Insights competitivos", ""]

    if not product.empty:
        platform_avg = product.groupby("platform", as_index=False)["precio_promedio"].mean().sort_values("precio_promedio")
        cheapest = platform_avg.iloc[0]
        rappi = platform_avg[platform_avg["platform"].eq("Rappi")]
        if not rappi.empty:
            rappi_price = float(rappi.iloc[0]["precio_promedio"])
            diff = rappi_price - float(cheapest["precio_promedio"])
            pct = diff / float(cheapest["precio_promedio"]) * 100 if cheapest["precio_promedio"] else 0
            lines += [
                "## 1. Posicionamiento de precio",
                f"**Hallazgo:** Rappi tiene un precio promedio de producto de ${rappi_price:.2f}. La plataforma más barata en la muestra es {cheapest['platform']} con ${float(cheapest['precio_promedio']):.2f}.",
                f"**Impacto:** La brecha promedio vs la opción más barata es de {pct:.1f}%. En productos ancla, diferencias superiores al 5-8% pueden afectar conversión.",
                "**Recomendación:** Usar el precio del producto como KPI primario de comparación. Revisar promociones o acuerdos por tienda antes de ajustar fees.",
                "",
            ]

    if not gaps.empty:
        worst = gaps.dropna(subset=["gap_vs_rappi_pct"]).sort_values("gap_vs_rappi_pct").head(1)
        if not worst.empty:
            row = worst.iloc[0]
            lines += [
                "## 2. Mayor ventaja competitiva frente a Rappi",
                f"**Hallazgo:** En {row['product_name']} para {row['address_label']}, {row['platform']} está {abs(float(row['gap_vs_rappi_pct'])):.1f}% por debajo de Rappi.",
                "**Impacto:** Este tipo de brecha en un producto comparable puede generar percepción de menor precio en la competencia.",
                "**Recomendación:** Priorizar revisión por dirección/producto usando `rappi_vs_competitors.csv`, no aplicar descuentos masivos sin validar recurrencia.",
                "",
            ]

    if not winners.empty:
        win_rate = winners.groupby("plataforma_mas_barata").size().sort_values(ascending=False)
        leader = win_rate.index[0]
        leader_rate = win_rate.iloc[0] / len(winners) * 100
        lines += [
            "## 3. Plataforma ganadora por producto y dirección",
            f"**Hallazgo:** {leader} aparece como la plataforma más barata en {leader_rate:.1f}% de las combinaciones producto-dirección comparadas.",
            "**Impacto:** El ranking por promedio puede ocultar diferencias locales; la métrica por ganador muestra dónde se gana o pierde en el punto de decisión del usuario.",
            "**Recomendación:** Revisar las direcciones donde Rappi no rankea primero y cruzarlas con zonas prioritarias de negocio.",
            "",
        ]

    eta_quality = quality[quality["eta_pct"] > 0]
    fee_quality = quality[(quality["delivery_fee_pct"] > 0) | (quality["service_fee_pct"] > 0)]
    lines += [
        "## 4. ETA y fees",
        "**Hallazgo:** ETA significa *Estimated Time of Arrival*: el tiempo estimado de entrega mostrado al usuario. Puede aparecer como valor único o rango. En esta implementación se guarda como `eta_min`, `eta_max` y `eta_avg`.",
    ]
    if len(eta_quality) < 2:
        lines.append("**Impacto:** La cobertura de ETA no alcanza para rankear plataformas; mostrar solo una plataforma como ranking sería engañoso.")
    else:
        lines.append("**Impacto:** La cobertura de ETA permite comparar tiempos entre al menos dos plataformas en la muestra actual.")
    if fee_quality.empty:
        lines.append("**Recomendación:** No comparar delivery fee, service fee ni total final desde páginas públicas de menú. Esas métricas requieren checkout, dirección confirmada o API aprobada.")
    else:
        lines.append("**Recomendación:** Comparar fees solo en las filas con evidencia de checkout o líneas explícitas de fee.")
    lines.append("")

    unavailable = quality[quality["disponibilidad_pct"] < 100]
    if not unavailable.empty:
        affected = ", ".join(unavailable["platform"].tolist())
        lines += [
            "## 5. Disponibilidad y robustez operacional",
            f"**Hallazgo:** Hay plataformas con disponibilidad menor al 100% en la muestra: {affected}.",
            "**Impacto:** La no disponibilidad afecta tanto la cobertura de datos como la experiencia real del usuario.",
            "**Recomendación:** Tratar disponibilidad como métrica propia, separada de precio. No imputar precios cuando la tienda está cerrada o no disponible.",
            "",
        ]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "generated_insights.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[DONE] {path}")


if __name__ == "__main__":
    main()
