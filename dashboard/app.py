import pandas as pd
import plotly.express as px
import streamlit as st

from src.paths import PROCESSED_DIR, REPORTS_DIR


def load_csv(name: str) -> pd.DataFrame:
    path = PROCESSED_DIR / name
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def money(value) -> str:
    return "Sin dato" if pd.isna(value) else f"${float(value):,.2f}"


def pct(value) -> str:
    return "0.0%" if pd.isna(value) else f"{float(value):.1f}%"


def rename(frame: pd.DataFrame, columns: dict[str, str]) -> pd.DataFrame:
    available = {key: label for key, label in columns.items() if key in frame.columns}
    return frame.rename(columns=available)


st.set_page_config(page_title="Competitive Intelligence", layout="wide")
st.title("Competitive Intelligence - McDonald's CDMX")

clean_path = PROCESSED_DIR / "competitive_clean.csv"
if not clean_path.exists():
    st.warning("Ejecuta primero el scraping y el analisis para generar data/processed/competitive_clean.csv.")
    st.stop()

clean = pd.read_csv(clean_path)
quality = load_csv("data_quality_summary.csv")
address_comparison = load_csv("address_product_comparison.csv")
rappi_gap = load_csv("rappi_vs_competitors.csv")
winners = load_csv("winners_by_address_product.csv")

platforms = sorted(clean["platform"].dropna().unique())
products = sorted(clean["product_name"].dropna().unique())
zones = sorted(clean["zone_type"].dropna().unique())

with st.sidebar:
    st.header("Filtros")
    selected_platforms = st.multiselect("Plataformas", platforms, default=platforms)
    selected_products = st.multiselect("Productos", products, default=products)
    selected_zones = st.multiselect("Zonas", zones, default=zones)

filtered = clean[
    clean["platform"].isin(selected_platforms)
    & clean["product_name"].isin(selected_products)
    & clean["zone_type"].isin(selected_zones)
].copy()
available_price = filtered[filtered["availability"].eq("available") & filtered["item_price"].notna()].copy()

price_avg = available_price["item_price"].mean()
eta_avg = filtered["eta_avg"].dropna().mean() if "eta_avg" in filtered else pd.NA
delivery_fee_avg = filtered["delivery_fee"].dropna().mean() if "delivery_fee" in filtered else pd.NA
service_fee_avg = filtered["service_fee"].dropna().mean() if "service_fee" in filtered else pd.NA

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Registros", f"{len(filtered):,}")
col2.metric("Disponibilidad", pct(filtered["is_available"].mean() * 100 if len(filtered) else 0))
col3.metric("Precio promedio", money(price_avg))
col4.metric("ETA promedio", "Sin dato" if pd.isna(eta_avg) else f"{eta_avg:.0f} min")
col5.metric("Delivery fee", money(delivery_fee_avg))

tab_summary, tab_products, tab_rappi, tab_fees, tab_quality, tab_insights, tab_issues = st.tabs(
    ["Resumen", "Productos", "Rappi vs comp.", "ETA y fees", "Calidad", "Insights", "Problemas"]
)

with tab_summary:
    left, right = st.columns([1.1, 1])
    with left:
        if not available_price.empty:
            by_platform = available_price.groupby("platform", as_index=False)["item_price"].mean().sort_values("item_price")
            fig = px.bar(by_platform, x="platform", y="item_price", text_auto=".2f", title="Precio promedio por plataforma")
            fig.update_layout(yaxis_title="Precio", xaxis_title="", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No hay precios validos para los filtros seleccionados.")
    with right:
        if not winners.empty:
            winner_chart = winners[winners["product_name"].isin(selected_products)]
            if not winner_chart.empty:
                counts = winner_chart["plataforma_mas_barata"].value_counts().reset_index()
                counts.columns = ["platform", "wins"]
                fig = px.pie(counts, names="platform", values="wins", hole=0.45, title="Ganador por producto-direccion")
                st.plotly_chart(fig, use_container_width=True)

    if not quality.empty:
        st.subheader("Lectura rapida de cobertura")
        coverage = quality[quality["platform"].isin(selected_platforms)].copy()
        st.dataframe(
            rename(
                coverage[
                    [
                        "platform",
                        "registros",
                        "disponibilidad_pct",
                        "precio_valido_pct",
                        "eta_pct",
                        "delivery_fee_pct",
                        "service_fee_pct",
                        "checkout_total_pct",
                    ]
                ],
                {
                    "platform": "Plataforma",
                    "registros": "Registros",
                    "disponibilidad_pct": "Disp. %",
                    "precio_valido_pct": "Precio %",
                    "eta_pct": "ETA %",
                    "delivery_fee_pct": "Delivery fee %",
                    "service_fee_pct": "Service fee %",
                    "checkout_total_pct": "Total checkout %",
                },
            ),
            use_container_width=True,
            hide_index=True,
        )

with tab_products:
    selected_product = st.selectbox("Producto", products)
    product_rows = available_price[available_price["product_name"].eq(selected_product)]
    if not product_rows.empty:
        by_platform = product_rows.groupby("platform", as_index=False)["item_price"].mean().sort_values("item_price")
        fig = px.bar(by_platform, x="platform", y="item_price", text_auto=".2f", title=f"Precio promedio - {selected_product}")
        fig.update_layout(yaxis_title="Precio", xaxis_title="", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

        detail = address_comparison[address_comparison["product_name"].eq(selected_product)] if not address_comparison.empty else pd.DataFrame()
        if not detail.empty:
            cols = [
                "address_label",
                "zone_type",
                "platform",
                "item_price",
                "price_rank",
                "eta_avg",
                "delivery_fee",
                "service_fee",
                "has_discount",
            ]
            st.dataframe(
                rename(
                    detail[[col for col in cols if col in detail.columns]],
                    {
                        "address_label": "Direccion",
                        "zone_type": "Zona",
                        "platform": "Plataforma",
                        "item_price": "Precio",
                        "price_rank": "Ranking precio",
                        "eta_avg": "ETA",
                        "delivery_fee": "Delivery fee",
                        "service_fee": "Service fee",
                        "has_discount": "Promo",
                    },
                ),
                use_container_width=True,
                hide_index=True,
            )
    else:
        st.info("No hay datos de precio para este producto con los filtros actuales.")

with tab_rappi:
    st.caption("Brecha negativa: el competidor esta mas barato que Rappi. Brecha positiva: el competidor esta mas caro.")
    if not rappi_gap.empty:
        view = rappi_gap[
            rappi_gap["product_name"].isin(selected_products)
            & rappi_gap["platform"].isin([p for p in selected_platforms if p != "Rappi"])
        ].copy()
        if not view.empty:
            fig = px.bar(
                view,
                x="product_name",
                y="gap_vs_rappi_pct",
                color="platform",
                barmode="group",
                title="Brecha porcentual vs Rappi",
            )
            fig.update_layout(xaxis_title="", yaxis_title="Brecha %")
            st.plotly_chart(fig, use_container_width=True)
            cols = ["address_label", "zone_type", "product_name", "platform", "item_price", "rappi_item_price", "gap_vs_rappi_abs", "gap_vs_rappi_pct"]
            st.dataframe(
                rename(
                    view[[col for col in cols if col in view.columns]],
                    {
                        "address_label": "Direccion",
                        "zone_type": "Zona",
                        "product_name": "Producto",
                        "platform": "Competidor",
                        "item_price": "Precio competidor",
                        "rappi_item_price": "Precio Rappi",
                        "gap_vs_rappi_abs": "Brecha $",
                        "gap_vs_rappi_pct": "Brecha %",
                    },
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No hay comparaciones con competidores para los filtros actuales.")
    else:
        st.info("No hay suficientes datos con Rappi y competidores para calcular brechas.")

with tab_fees:
    st.caption("ETA es el tiempo estimado de entrega. Los fees se muestran solo cuando la plataforma los expone en menu, carrito o checkout.")
    if not quality.empty:
        fee_cols = [
            "platform",
            "eta_pct",
            "eta_promedio",
            "delivery_fee_pct",
            "delivery_fee_promedio",
            "service_fee_pct",
            "service_fee_promedio",
            "checkout_total_pct",
            "checkout_total_promedio",
        ]
        fee_quality = quality[quality["platform"].isin(selected_platforms)].copy()
        st.dataframe(
            rename(
                fee_quality[[col for col in fee_cols if col in fee_quality.columns]],
                {
                    "platform": "Plataforma",
                    "eta_pct": "Cobertura ETA %",
                    "eta_promedio": "ETA promedio",
                    "delivery_fee_pct": "Cobertura delivery %",
                    "delivery_fee_promedio": "Delivery promedio",
                    "service_fee_pct": "Cobertura service %",
                    "service_fee_promedio": "Service promedio",
                    "checkout_total_pct": "Cobertura total %",
                    "checkout_total_promedio": "Total promedio",
                },
            ),
            use_container_width=True,
            hide_index=True,
        )

    charts = st.columns(2)
    with charts[0]:
        eta_rows = filtered.dropna(subset=["eta_avg"])
        if not eta_rows.empty:
            eta_chart = eta_rows.groupby("platform", as_index=False)["eta_avg"].mean().sort_values("eta_avg")
            st.plotly_chart(px.bar(eta_chart, x="platform", y="eta_avg", text_auto=".0f", title="ETA promedio"), use_container_width=True)
        else:
            st.info("Sin ETA visible en los filtros actuales.")
    with charts[1]:
        delivery_rows = filtered.dropna(subset=["delivery_fee"])
        if not delivery_rows.empty:
            delivery_chart = delivery_rows.groupby("platform", as_index=False)["delivery_fee"].mean().sort_values("delivery_fee")
            st.plotly_chart(px.bar(delivery_chart, x="platform", y="delivery_fee", text_auto=".2f", title="Delivery fee promedio"), use_container_width=True)
        else:
            st.info("Sin delivery fee visible en los filtros actuales.")

    if pd.isna(service_fee_avg):
        st.warning("Service fee y total checkout pueden requerir llegar al checkout; si la cobertura queda baja, no conviene compararlos como ranking.")
    else:
        st.metric("Service fee promedio", money(service_fee_avg))

with tab_quality:
    if quality.empty:
        st.info("Falta data_quality_summary.csv. Ejecuta generate_comparisons.")
    else:
        st.dataframe(quality, use_container_width=True, hide_index=True)

with tab_insights:
    insights_path = REPORTS_DIR / "generated_insights.md"
    if insights_path.exists():
        st.markdown(insights_path.read_text(encoding="utf-8"))
    else:
        st.info("Ejecuta: python -m src.analysis.generate_insights")

with tab_issues:
    issues = filtered[~filtered["status"].eq("success")]
    if issues.empty:
        st.success("No hay registros con error o parcialidad en los filtros actuales.")
    else:
        cols = ["platform", "address", "product_name", "availability", "status", "error_message", "source_url"]
        st.dataframe(
            rename(
                issues[[col for col in cols if col in issues.columns]],
                {
                    "platform": "Plataforma",
                    "address": "Direccion",
                    "product_name": "Producto",
                    "availability": "Disponibilidad",
                    "status": "Estado",
                    "error_message": "Error",
                    "source_url": "URL",
                },
            ),
            use_container_width=True,
            hide_index=True,
        )
