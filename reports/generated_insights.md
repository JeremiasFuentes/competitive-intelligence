# Insights competitivos

## 1. Posicionamiento de precio
**Hallazgo:** Rappi tiene un precio promedio de producto de $143.00. La plataforma más barata en la muestra es Rappi con $143.00.
**Impacto:** La brecha promedio vs la opción más barata es de 0.0%. En productos ancla, diferencias superiores al 5-8% pueden afectar conversión.
**Recomendación:** Usar el precio del producto como KPI primario de comparación. Revisar promociones o acuerdos por tienda antes de ajustar fees.

## 2. Mayor ventaja competitiva frente a Rappi
**Hallazgo:** En Nuggets 10 piezas para Av. Presidente Masaryk 111, Polanco, CDMX, DiDi Food está 15.1% por debajo de Rappi.
**Impacto:** Este tipo de brecha en un producto comparable puede generar percepción de menor precio en la competencia.
**Recomendación:** Priorizar revisión por dirección/producto usando `rappi_vs_competitors.csv`, no aplicar descuentos masivos sin validar recurrencia.

## 3. Plataforma ganadora por producto y dirección
**Hallazgo:** Rappi aparece como la plataforma más barata en 66.7% de las combinaciones producto-dirección comparadas.
**Impacto:** El ranking por promedio puede ocultar diferencias locales; la métrica por ganador muestra dónde se gana o pierde en el punto de decisión del usuario.
**Recomendación:** Revisar las direcciones donde Rappi no rankea primero y cruzarlas con zonas prioritarias de negocio.

## 4. ETA y fees
**Hallazgo:** ETA significa *Estimated Time of Arrival*: el tiempo estimado de entrega mostrado al usuario. Puede aparecer como valor único o rango. En esta implementación se guarda como `eta_min`, `eta_max` y `eta_avg`.
**Impacto:** La cobertura de ETA permite comparar tiempos entre al menos dos plataformas en la muestra actual.
**Recomendación:** Comparar fees solo en las filas con evidencia de checkout o líneas explícitas de fee.
