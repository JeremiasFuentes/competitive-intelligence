# Competitive Intelligence para delivery apps

Proyecto de scraping, limpieza, analisis y dashboard para comparar informacion publica de McDonald's en Rappi, Uber Eats y DiDi Food en Ciudad de Mexico.

## Objetivo

El sistema simula el flujo de un usuario que consulta productos comparables por direccion y plataforma. La salida permite responder:

- que plataforma muestra mejor precio por producto;
- donde Rappi queda por encima o por debajo de competidores;
- que cobertura real tienen precio, disponibilidad, ETA y fees;
- que registros no son comparables por falta de datos o cambios de la plataforma.

## Alcance actual

- Plataformas: Rappi, Uber Eats y DiDi Food.
- Ciudad: CDMX.
- Direcciones configuradas: 20 puntos en `config/addresses.csv`.
- Comercio objetivo: McDonald's.
- Productos objetivo:
  - `quarter_pounder`: Cuarto de Libra.
  - `big_mac`: Big Mac.
  - `nuggets_10`: Nuggets 10 piezas.


## Instalacion

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install
```

## Ejecucion

Demo sin navegar sitios reales:

```powershell
python -m src.main --mode demo --limit 3
python -m src.analysis.clean_data
python -m src.analysis.generate_comparisons
python -m src.analysis.generate_insights
python -m streamlit run dashboard/app.py
```

Corrida real corta:

```powershell
python -m src.main --mode all --limit 3
python -m src.analysis.clean_data
python -m src.analysis.generate_comparisons
python -m src.analysis.generate_insights
python -m src.analysis.generate_charts
python -m streamlit run dashboard/app.py
```

Corrida real completa:

```powershell
python -m src.main --mode all --limit 20
python -m src.analysis.clean_data
python -m src.analysis.generate_comparisons
python -m src.analysis.generate_insights
python -m src.analysis.generate_charts
python -m src.analysis.compare_product --product quarter_pounder
python -m src.analysis.compare_product --product big_mac
python -m src.analysis.compare_product --product nuggets_10
python -m streamlit run dashboard/app.py
```

Variables utiles:

```powershell
$env:HEADLESS="true"      # false para ver el navegador
$env:SLOW_MO_MS="50"      # ralentiza acciones de Playwright
$env:MAX_RETRIES="3"      # intentos por plataforma/direccion
```

## Arquitectura

```text
config/
  addresses.csv                  Direcciones de prueba
  products.yml                   Productos y keywords
  *_store_targets.csv            Targets/fallbacks por plataforma

src/
  paths.py                       Rutas canonicas del proyecto
  main.py                        Orquestador CLI
  config_loader.py               Carga de configuracion
  models.py                      Modelo ScrapedItem
  scrapers/
    base.py                      Contrato comun
    browser.py                   Contexto Playwright y bloqueo externo
    menu_page_scraper.py         Extraccion comun de menu/productos
    address_first_menu_scraper.py Helpers de direccion y fallback
    rappi.py                     Flujo Rappi
    uber_eats.py                 Flujo Uber Eats
    didi_food.py                 Flujo DiDi Food
    product_context.py           Tarjeta/modal/fallback de producto
  services/
    text_parser.py               Normalizacion y parseo de precio/ETA/fees
  analysis/
    clean_data.py                Limpieza y flags de calidad
    generate_comparisons.py      Tablas comparativas
    generate_insights.py         Insights narrativos
    generate_charts.py           Graficos PNG
    compare_product.py           Reporte por producto

dashboard/
  app.py                         Dashboard Streamlit

data/raw/                        CSVs crudos por corrida
data/processed/                  Datasets analiticos
reports/                         Insights, comparaciones y graficos
```

## Calidad

Tests:

```powershell
python -m pytest -q
```

Linting opcional:

```powershell
python -m pip install -r requirements-dev.txt
python -m ruff check .
```


## Flujo por plataforma

### Rappi

1. Limpia cookies, localStorage y sessionStorage antes de cada direccion.
2. Abre la home.
3. Escribe la direccion en el input real de entrega.
4. Selecciona una sugerencia de direccion.
5. Valida que la direccion visible coincida al menos por calle/numero.
6. Usa el redirect/listing de Rappi para abrir el McDonald's cercano.
7. Extrae productos desde tarjeta, modal o texto visible.

Este reset por direccion evita que Rappi reutilice silenciosamente la primera direccion.

### Uber Eats

1. Limpia estado antes de cada direccion.
2. Escribe la direccion de entrega y confirma con `ArrowDown` + `Enter`.
3. Valida que la pagina muestre la direccion esperada.
4. Prioriza URLs configuradas con el contexto de entrega ya seteado.
5. Si no sirven, busca McDonald's y descarta resultados basura como `dummy` u otras ciudades.
6. Extrae precio, ETA y delivery fee cuando aparecen visibles.

Esto corrige el problema de que Uber quedara pegado al primer local.

### DiDi Food

DiDi se maneja con paginas publicas SEO de `web.didiglobal.com`, porque el sitio transaccional `didi-food.com` redirige a login antes de mostrar tienda/carrito. Por eso:

- precio de producto: disponible desde pagina publica;
- ETA: no disponible publicamente en esta fuente;
- delivery fee, service fee y checkout total: no disponibles sin sesion/login.

El scraper no inventa esos valores. El dashboard muestra cobertura 0% para esas metricas en DiDi.

## Extraccion de productos

El extractor usa tres niveles:

1. Modal o detalle de producto, si existe y contiene el producto correcto.
2. Tarjeta/contenedor del producto.
3. Texto completo de pagina como fallback.


## Metricas

- `item_price`: precio visible del producto. Es la metrica principal.
- `eta_min`, `eta_max`, `eta_avg`: tiempo estimado de entrega visible.
- `delivery_fee`: cargo de envio visible. `Envio Gratis` se registra como `0.0` cuando esta junto a una etiqueta de envio.


## Outputs principales

- `data/raw/competitive_scraping_*.csv`
- `data/processed/competitive_clean.csv`
- `data/processed/data_quality_summary.csv`
- `data/processed/product_platform_summary.csv`
- `data/processed/address_product_comparison.csv`
- `data/processed/rappi_vs_competitors.csv`
- `data/processed/winners_by_address_product.csv`
- `reports/generated_insights.md`
- `reports/product_comparison_<product_id>.md`
- `reports/charts/*.png`

## Dashboard

```powershell
python -m streamlit run dashboard/app.py
```

El dashboard separa:

- resumen ejecutivo;
- comparacion por producto;
- brechas Rappi vs competidores;
- ETA y fees con cobertura;
- calidad de datos;
- insights narrativos;
- registros problematicos.

## Tradeoffs

- Se prioriza informacion publica visible. No se usan APIs privadas ni se fuerza checkout autenticado.
- Rappi y Uber requieren estado por direccion; por eso se limpia sesion antes de cada direccion.
- Uber puede tener locales configurados como fallback porque los resultados de busqueda pueden incluir tiendas no deseadas.
- DiDi tiene buena cobertura de precios en paginas SEO, pero no expone ETA/fees sin login.
- Los sitios cambian HTML con frecuencia; por eso el extractor combina selectores, texto visible y fallback configurado.
- Los datos de fees solo se comparan cuando existe cobertura suficiente. La ausencia se reporta como calidad, no se imputa.

## Limitaciones conocidas

- `service_fee` y `observed_total` suelen requerir checkout.
- DiDi no entrega ETA/fees desde la fuente publica actual.
- Algunas direcciones pueden mapear a una sucursal distinta a la esperada por logica propia de la plataforma.
- Los precios y promos son snapshots: pueden variar por hora, sesion, inventario o usuario nuevo.

## Mejoras futuras

- Agregar almacenamiento historico para tendencias por dia/hora.
- Separar credenciales opcionales para flujos autenticados aprobados.
- Agregar alertas cuando Rappi pierde precio o ETA frente a competidores.
- Ejecutar jobs programados y persistir resultados en base SQL.
- Agregar pruebas Playwright con fixtures HTML por plataforma.
- Versionar schemas de CSV para compatibilidad entre corridas.
