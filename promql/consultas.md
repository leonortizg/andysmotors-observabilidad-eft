# Consultas PromQL · Andys Motors EFT

Consultas que aíslan las fallas del incidente INC-2026-1114. Las 5 primeras apuntan a **fallas de
infraestructura** (lo que exige la pauta); las siguientes son de negocio y de pérdidas.

**Cómo están optimizadas**

1. **Agregar antes de calcular.** `histogram_quantile` recibe `sum by (servicio, le)(rate(...))`:
   primero se suman los buckets de todas las rutas y métodos y después se calcula un solo cuantil
   por plataforma. Calcular el cuantil por ruta y promediarlo daría un número incorrecto y costaría más.
2. **Reglas de grabación.** Las expresiones pesadas se calculan una vez cada 15 s en Prometheus
   (`monitoring/prometheus/rules/andysmotors.yml`) y se guardan como series nuevas
   (`andys:http_latencia_p95:5m`, etc.). Los paneles y las alertas leen esa serie: el SLI tiene **una sola
   definición** y Grafana no recalcula miles de buckets en cada refresco.
3. **Filtrar en la ingesta.** `metric_relabel_configs` descarta las series de `/metrics` y `/health`
   antes de guardarlas: no se gasta disco en tráfico de monitoreo y no distorsionan el p95 ni la tasa de errores.
4. **Agregación por baja cardinalidad.** Solo se agrupa por `servicio` (6 valores), `destino`, `sucursal`
   (5) o `resultado` (3), nunca por `request_id` ni por cliente.
5. **Ventanas acordes al objetivo.** `[5m]` para los SLI técnicos (suaviza el ruido) y `[2m]` para los de
   negocio, que buscan detectar en minutos.

---

## Q1 · Latencia p95 por plataforma (falla: `db_lenta`, `gateway_lento`)

```promql
histogram_quantile(0.95,
  sum by (servicio, le) (rate(http_request_duration_seconds_bucket{job="andysmotors"}[5m])))
```

- Regla de grabación: `andys:http_latencia_p95:5m`.
- Umbrales: SLO 2 s (amarillo), SLA 3 s (rojo). Alerta `LatenciaP95SobreSLA`.
- Qué aísla: con `db_lenta` suben juntas stock, CRM y pagos (dependencia común, la base de datos); con
  `gateway_lento` sube **solo** pagos.

![Q1 en Prometheus](../evidencias/capturas/Q1_promql_latencia_p95.png)

## Q2 · Degradación transversal de la base de datos (falla: `db_lenta`)

```promql
count(andys:http_latencia_p95:5m{servicio=~"stock|agenda|crm|pagos"} > 0.5) >= 2
```

- Cuenta cuántas plataformas que usan la BD tienen p95 > 500 ms **al mismo tiempo**. Dos o más a la vez
  indican una causa común (la BD) y no un problema de una sola aplicación.
- Por qué 500 ms: en la validación el p95 de stock y CRM pasó de ~5 ms a ~0,94 s. Nunca cruzó el SLO de 2 s,
  así que una alerta de SLO **no habría detectado** el reporte de Marketing. 500 ms es 100 veces la línea
  base y el 25 % del presupuesto de latencia.
- Alerta `DegradacionTransversalBD`.

![Q2 en Prometheus](../evidencias/capturas/Q2_promql_degradacion_bd.png)

## Q3 · Latencia p95 del proveedor externo de pagos (falla: `gateway_lento`)

```promql
histogram_quantile(0.95,
  sum by (servicio, destino, le) (rate(dependencia_request_duration_seconds_bucket[5m])))
```

- Regla `andys:dependencia_latencia_p95:5m`. Alerta `ProveedorPagosLento` (> 2 s en `destino="gateway-externo"`).
- Responde a «¿el problema es nuestro o del proveedor?» con datos propios, que el 14-nov no existían:
  el ticket de pagos se trató como P3 durante una hora.

![Q3 en Prometheus](../evidencias/capturas/Q3_promql_latencia_dependencias.png)

## Q4 · Tasa de errores 5xx y disponibilidad por plataforma

```promql
(
  sum by (servicio) (rate(http_requests_total{job="andysmotors",status_code=~"5.."}[5m]))
  or
  sum by (servicio) (rate(http_requests_total{job="andysmotors"}[5m])) * 0
)
/
sum by (servicio) (rate(http_requests_total{job="andysmotors"}[5m]))
```

- Regla `andys:http_errores_5xx:ratio5m`; disponibilidad = `1 - esto` (`andys:disponibilidad:ratio5m`).
- El `or ... * 0` devuelve 0 en vez de «sin datos» cuando no hubo ningún 5xx.
- Los `402` de pagos rechazados **no** cuentan como indisponibilidad: son una respuesta de negocio válida y se
  miden en Q7.
- Hallazgo: el proveedor externo devuelve ~1 % de errores 502 siempre, por lo que Pagos opera cerca de 99 %
  y nunca cumple el SLO de 99,5 %.

![Q4 en Prometheus](../evidencias/capturas/Q4_promql_errores_5xx.png)

## Q5 · Saturación de la instancia EC2 (node_exporter)

```promql
100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))          # CPU %
100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)  # Memoria %
up == 0                                                                  # target caído
```

- Alertas `CPUAltaInstancia` (> 85 % por 5 min), `MemoriaAltaInstancia` (> 90 %) y `TargetCaido`.
- En el incidente la CPU nunca superó el 46 %. Este panel se mantiene para **demostrar** que la
  infraestructura sana no implica negocio sano.

---

## Q6 · Éxito de negocio de Agenda (falla: `agenda_silenciosa`)

```promql
sum(rate(agendamientos_confirmados_total[2m]))
/
sum(rate(agendamientos_solicitados_total[2m]))
```

- Regla `andys:agenda_exito:ratio2m`. Alerta `AgendaNoPersisteAgendamientos` (< 98 % = SLA, durante 1 min).
- Es **la** consulta que faltó el 14-nov: ninguna métrica técnica cambia con esta falla.

## Q7 · Pagos fallidos sobre el total (falla: `gateway_rechazos`)

```promql
sum(rate(pagos_total{resultado=~"rechazado|error"}[2m])) / sum(rate(pagos_total[2m]))
```

- Alerta `PagosFallidosSobreNormal` (> 10 %, es decir 2,5 veces el 4 % normal).

## Q8 · Oportunidades vinculadas a un cliente (falla: `crm_huerfano`)

```promql
sum(rate(oportunidades_vinculadas_total[2m])) / sum(rate(oportunidades_creadas_total[2m]))
```

## Q9 · Pérdida estimada en CLP (dashboard de Costos y Pérdidas)

```promql
# Ritmo de pérdida (CLP por minuto)
clamp_min(sum(rate(agendamientos_solicitados_total[2m])) - sum(rate(agendamientos_confirmados_total[2m])), 0) * 60 * 279720
clamp_min(sum(rate(oportunidades_creadas_total[2m])) - sum(rate(oportunidades_vinculadas_total[2m])), 0) * 60 * 186480
clamp_min(sum(rate(pagos_total{resultado=~"rechazado|error"}[2m])) - 0.04 * sum(rate(pagos_total[2m])), 0) * 60 * 0.22 * 1132200

# Pérdida acumulada en el rango visible de Grafana (millones de CLP)
clamp_min(sum(increase(agendamientos_solicitados_total[$__range]))
        - sum(increase(agendamientos_confirmados_total[$__range])), 0) * 279720 / 1e6
```

- `clamp_min(..., 0)` evita pérdidas negativas por el desfase entre dos contadores.
- En pagos solo se valoriza lo que **excede** el 4 % normal y, de eso, el 22 % que abandona la compra
  (mismo método que el post-mortem §4.3).
