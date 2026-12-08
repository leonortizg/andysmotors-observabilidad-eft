#!/usr/bin/env python3
"""Genera los tres dashboards de Grafana (JSON) de la EFT de Andys Motors.

Se escriben como codigo para que los tres compartan las mismas reglas de
diseno (unidades, umbrales SLO, colores) y para que cualquier cambio quede
versionado. Salida: monitoring/grafana/dashboards/*.json, que Grafana carga
solo por aprovisionamiento (provisioning/dashboards/dashboards.yml).

    python3 monitoring/grafana/generar_dashboards.py

Convenciones:
  - Datasource Prometheus uid "prometheus"; CloudWatch uid "cloudwatch".
  - Umbrales = SLO (amarillo) y SLA (rojo) del POST-MORTEM §2.3.
  - Montos en millones de pesos ("MM CLP"), el lenguaje de la gerencia.
"""
import json
from pathlib import Path

SALIDA = Path(__file__).parent / "dashboards"
PROM = {"type": "prometheus", "uid": "prometheus"}
CW = {"type": "cloudwatch", "uid": "cloudwatch"}

# --- Parametros FinOps (README §4.6 y finops/proyeccion_financiera.py) -------
COSTO_OBS_USD_MES = 211.32          # finops/proyeccion_financiera.py (produccion)
TIPO_CAMBIO = 950
COSTO_OBS_CLP_MES = COSTO_OBS_USD_MES * TIPO_CAMBIO          # 200.754
COSTO_OBS_MM_MES = round(COSTO_OBS_CLP_MES / 1e6, 4)         # 0,2008 MM CLP
COSTO_OBS_MM_ANUAL = round(COSTO_OBS_CLP_MES * 12 / 1e6, 4)  # 2,4090 MM CLP

# --- Umbrales reutilizables ----------------------------------------------------
def pasos(*p):
    """p = [(valor|None, color), ...] -> thresholds absolutos de Grafana."""
    return {"mode": "absolute", "steps": [{"value": v, "color": c} for v, c in p]}

UMB_EXITO = pasos((None, "red"), (0.98, "yellow"), (0.99, "green"))        # SLA 98 / SLO 99
UMB_DISP = pasos((None, "red"), (0.99, "yellow"), (0.995, "green"))        # SLA 99 / SLO 99,5
UMB_LAT = pasos((None, "green"), (2, "yellow"), (3, "red"))                # SLO 2 s / SLA 3 s
UMB_PCT_INFRA = pasos((None, "green"), (70, "yellow"), (85, "red"))        # capacidad EC2
UMB_PAGOS_OK = pasos((None, "red"), (0.90, "yellow"), (0.94, "green"))     # normal 96 %
UMB_ERR = pasos((None, "green"), (0.005, "yellow"), (0.01, "red"))         # 1 - disponibilidad
UMB_PERDIDA = pasos((None, "green"), (0.0001, "yellow"), (COSTO_OBS_MM_MES, "red"))

_id = 0


def panel(tipo, titulo, x, y, w, h, targets, unidad="short", umbrales=None,
          desc="", decimales=None, opciones=None, defaults_extra=None,
          overrides=None, datasource=PROM, transformations=None):
    global _id
    _id += 1
    defaults = {"unit": unidad, "color": {"mode": "thresholds"}}
    if umbrales:
        defaults["thresholds"] = umbrales
    if decimales is not None:
        defaults["decimals"] = decimales
    if defaults_extra:
        defaults.update(defaults_extra)
    p = {
        "id": _id, "type": tipo, "title": titulo, "description": desc,
        "datasource": datasource,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": targets,
        "fieldConfig": {"defaults": defaults, "overrides": overrides or []},
        "options": opciones or {},
    }
    if transformations:
        p["transformations"] = transformations
    return p


def q(expr, leyenda="", ref="A", instant=False):
    t = {"refId": ref, "expr": expr, "legendFormat": leyenda, "datasource": PROM}
    if instant:
        t.update({"instant": True, "range": False})
    return t


def serie_temporal(eje_y, linea_umbral=True, apilado=False, barras=False):
    """fieldConfig.custom de un timeseries: eje con titulo y lineas de umbral."""
    c = {
        "axisLabel": eje_y, "axisPlacement": "auto", "drawStyle": "bars" if barras else "line",
        "lineWidth": 2, "fillOpacity": 25 if (apilado or barras) else 10,
        "showPoints": "never", "spanNulls": True,
        "thresholdsStyle": {"mode": "line+area" if linea_umbral else "off"},
        "stacking": {"mode": "normal" if apilado else "none", "group": "A"},
    }
    return {"custom": c}


LEYENDA = {"legend": {"displayMode": "table", "placement": "bottom",
                      "calcs": ["lastNotNull", "max"]},
           "tooltip": {"mode": "multi", "sort": "desc"}}
STAT = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        "colorMode": "background", "graphMode": "area", "textMode": "value_and_name",
        "justifyMode": "center", "orientation": "auto"}
GAUGE = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
         "showThresholdMarkers": True, "showThresholdLabels": True}
BARGAUGE = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "displayMode": "gradient", "orientation": "horizontal", "showUnfilled": True,
            "valueMode": "color", "namePlacement": "left"}


def texto(titulo, md, x, y, w, h):
    global _id
    _id += 1
    return {"id": _id, "type": "text", "title": titulo,
            "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "options": {"mode": "markdown", "content": md}}


def dashboard(uid, titulo, desc, paneles, tags, refresco="10s", desde="now-1h"):
    return {
        "uid": uid, "title": titulo, "description": desc, "tags": tags,
        "timezone": "browser", "editable": True, "schemaVersion": 39,
        "refresh": refresco, "time": {"from": desde, "to": "now"},
        "timepicker": {"refresh_intervals": ["5s", "10s", "30s", "1m"]},
        "panels": paneles, "templating": {"list": []},
        "annotations": {"list": [{
            # Marca en todos los graficos el momento en que una alerta de
            # Prometheus pasa a FIRING: permite medir la deteccion visualmente.
            "name": "Alertas SLO (Prometheus)", "enable": True, "iconColor": "red",
            "datasource": PROM, "expr": 'ALERTS{alertstate="firing", alertname!="TargetCaido"}',
            "titleFormat": "{{alertname}}", "textFormat": "{{resumen}}",
            "step": "15s", "useValueForTime": False,
        }]},
    }


# =============================================================================
# 1. INFRAESTRUCTURA · audiencia: equipo tecnico (SRE / plataforma)
# =============================================================================
_id = 0
infra = [
    texto("Cómo leer este tablero",
          "**Audiencia: equipo técnico.** Métricas RED por plataforma (Rate, Errors, Duration) "
          "y USE de la EC2. Umbrales: **p95 ≤ 2 s (SLO) / ≤ 3 s (SLA)**, "
          "**disponibilidad ≥ 99,5 % (SLO) / ≥ 99,0 % (SLA)**. Las marcas rojas verticales son "
          "alertas de Prometheus en estado *FIRING*.", 0, 0, 24, 2),
    panel("gauge", "CPU de la EC2 (%)", 0, 2, 4, 6,
          [q('100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))', "CPU", instant=True)],
          "percent", UMB_PCT_INFRA, "node_exporter · amarillo 70 %, rojo 85 %", 1,
          GAUGE, {"min": 0, "max": 100}),
    panel("gauge", "Memoria usada de la EC2 (%)", 4, 2, 4, 6,
          [q("100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)", "Memoria", instant=True)],
          "percent", UMB_PCT_INFRA, "t3.medium = 4 GB para 11 contenedores", 1, GAUGE, {"min": 0, "max": 100}),
    panel("gauge", "Disco raíz usado (%)", 8, 2, 4, 6,
          [q('100 * (1 - node_filesystem_avail_bytes{mountpoint="/",fstype!="rootfs"} / node_filesystem_size_bytes{mountpoint="/",fstype!="rootfs"})', "Disco /", instant=True)],
          "percent", UMB_PCT_INFRA, "TSDB de Prometheus con retención 7 d / 2 GB", 1, GAUGE, {"min": 0, "max": 100}),
    panel("bargauge", "Disponibilidad técnica por plataforma (no-5xx, 5 min)", 12, 2, 12, 6,
          [q("andys:disponibilidad:ratio5m", "{{servicio}}", instant=True)],
          "percentunit", UMB_DISP, "SLI = respuestas no-5xx / totales. Verde ≥ 99,5 % · amarillo ≥ 99 % · rojo < 99 % (SLA)",
          2, BARGAUGE, {"min": 0.9, "max": 1}),

    panel("timeseries", "Latencia p95 por plataforma (segundos)", 0, 8, 12, 9,
          [q("andys:http_latencia_p95:5m", "{{servicio}}")],
          "s", UMB_LAT, "histogram_quantile(0.95) sobre http_request_duration_seconds. Línea amarilla = SLO 2 s, roja = SLA 3 s",
          2, LEYENDA, {**serie_temporal("p95 (s)"), "min": 0}),
    panel("timeseries", "Latencia p95 de dependencias (segundos)", 12, 8, 12, 9,
          [q("andys:dependencia_latencia_p95:5m", "{{servicio}} → {{destino}}")],
          "s", UMB_LAT, "Cuánto tarda OTRA plataforma o el proveedor externo en responder. Aísla gateway_lento",
          2, LEYENDA, {**serie_temporal("p95 dependencia (s)"), "min": 0}),

    panel("timeseries", "Tasa de errores 5xx por plataforma (%)", 0, 17, 8, 8,
          [q("andys:http_errores_5xx:ratio5m", "{{servicio}}")],
          "percentunit", UMB_ERR, "Proporción de respuestas 5xx. Rojo > 1 % = SLA de disponibilidad roto",
          2, LEYENDA, {**serie_temporal("% de respuestas 5xx"), "min": 0}),
    panel("timeseries", "Peticiones por segundo por plataforma (req/s)", 8, 17, 8, 8,
          [q("andys:http_requests:rate5m", "{{servicio}}")],
          "reqps", None, "Rate de RED. db_lenta reduce las peticiones completadas",
          1, LEYENDA, serie_temporal("req/s", linea_umbral=False, apilado=True)),
    panel("timeseries", "Respuestas HTTP por código (req/s)", 16, 17, 8, 8,
          [q('sum by (status_code) (rate(http_requests_total{job="andysmotors"}[2m]))', "HTTP {{status_code}}")],
          "reqps", None, "Los 402 = pagos rechazados por el proveedor (gateway_rechazos); 502/504 = dependencia caída o en timeout",
          2, LEYENDA, serie_temporal("req/s", linea_umbral=False, apilado=True),
          overrides=[{"matcher": {"id": "byRegexp", "options": "HTTP 5.*"},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": "red"}}]},
                     {"matcher": {"id": "byName", "options": "HTTP 402"},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": "orange"}}]}]),

    panel("state-timeline", "Estado de los targets de Prometheus (1 = UP)", 0, 25, 12, 7,
          [q("up", "{{job}} {{instance}}")],
          "short", pasos((None, "red"), (1, "green")), "Si un exporter cae, Prometheus lo ve aquí antes que el cliente",
          0, {"showValue": "never", "mergeValues": True, "rowHeight": 0.8,
              "legend": {"displayMode": "list", "placement": "bottom"}},
          {"mappings": [{"type": "value", "options": {"0": {"text": "DOWN"}, "1": {"text": "UP"}}}]}),
    panel("stat", "Backends HAProxy activos", 12, 25, 6, 7,
          [q('haproxy_backend_active_servers{proxy=~"bk_.*"}', "{{proxy}}", instant=True)],
          "short", pasos((None, "red"), (1, "green")),
          "Vista del balanceador: en el incidente todo estaba 'verde' aquí. Un backend UP no garantiza negocio sano",
          0, {**STAT, "graphMode": "none"}),
    panel("timeseries", "Red de la EC2 (bytes/s)", 18, 25, 6, 7,
          [q('sum(rate(node_network_receive_bytes_total{device!~"lo|veth.*|docker.*|br-.*"}[2m]))', "Recibido"),
           q('-sum(rate(node_network_transmit_bytes_total{device!~"lo|veth.*|docker.*|br-.*"}[2m]))', "Enviado", "B")],
          "Bps", None, "Recibido arriba / enviado abajo", 0, LEYENDA, serie_temporal("bytes/s", False)),
]

# =============================================================================
# 2. NEGOCIO · audiencia: gerencia comercial (lenguaje ejecutivo)
# =============================================================================
_id = 0
negocio = [
    texto("¿Está funcionando el negocio?",
          "**Audiencia: Gerencia Comercial.** Cada indicador responde una pregunta del negocio. "
          "**Verde** = dentro de la meta (SLO 99 %) · **Amarillo** = bajo la meta, aún dentro del compromiso (SLA 98 %) · "
          "**Rojo** = compromiso incumplido, se notifica a soporte.", 0, 0, 24, 2),
    panel("stat", "¿Se guardan las visitas agendadas?", 0, 2, 6, 6,
          [q("andys:agenda_exito:ratio2m", "Visitas guardadas / solicitadas")],
          "percentunit", UMB_EXITO, "Meta ≥ 99 % · compromiso ≥ 98 %. En el incidente fue 0 % durante 4 h 38 min",
          1, STAT, {"min": 0, "max": 1}),
    panel("stat", "¿Los vendedores ven a sus clientes?", 6, 2, 6, 6,
          [q("andys:crm_vinculacion:ratio2m", "Oportunidades con cliente / creadas")],
          "percentunit", UMB_EXITO, "Oportunidades del CRM asociadas a un cliente", 1, STAT, {"min": 0, "max": 1}),
    panel("stat", "¿Se están aprobando los pagos?", 12, 2, 6, 6,
          [q("1 - andys:pagos_fallidos:ratio2m", "Pagos aprobados / totales")],
          "percentunit", UMB_PAGOS_OK, "Normal ≈ 96 %. Bajo 90 % = rechazos anómalos del proveedor", 1, STAT, {"min": 0, "max": 1}),
    panel("stat", "Monto transado en el período", 18, 2, 6, 6,
          [q("sum(increase(monto_transado_clp_total[$__range])) / 1e6", "Pagos aprobados", instant=True)],
          "suffix: MM CLP", pasos((None, "blue")), "Millones de pesos aprobados en el rango de tiempo visible",
          1, {**STAT, "colorMode": "value", "graphMode": "none"}),

    panel("timeseries", "Visitas agendadas: solicitadas vs. realmente guardadas (por minuto)", 0, 8, 12, 9,
          [q("sum(rate(agendamientos_solicitados_total[2m])) * 60", "Solicitadas por clientes"),
           q("sum(rate(agendamientos_confirmados_total[2m])) * 60", "Guardadas en el sistema", "B"),
           q('sum(rate(visitas_agendadas_sitio_total{resultado="ok"}[2m])) * 60', "Lo que el sitio web cree que se agendó", "C")],
          "suffix: visitas/min", None,
          "Si 'Guardadas' cae mientras 'Solicitadas' sigue: el cliente recibe confirmación pero la sucursal no lo espera",
          1, LEYENDA, {**serie_temporal("visitas por minuto", False), "min": 0},
          overrides=[{"matcher": {"id": "byName", "options": "Guardadas en el sistema"},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": "green"}},
                                     {"id": "custom.lineWidth", "value": 4}]},
                     {"matcher": {"id": "byName", "options": "Solicitadas por clientes"},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": "blue"}}]},
                     {"matcher": {"id": "byName", "options": "Lo que el sitio web cree que se agendó"},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": "purple"}},
                                     {"id": "custom.lineStyle", "value": {"fill": "dash", "dash": [10, 10]}}]}]),
    panel("bargauge", "Clientes con visita confirmada que NO fue guardada, por sucursal", 12, 8, 12, 9,
          [q("round(sum by (sucursal) (clamp_min(increase(agendamientos_solicitados_total[$__range]) - increase(agendamientos_confirmados_total[$__range]), 0)))",
             "{{sucursal}}", instant=True)],
          "suffix: clientes", pasos((None, "green"), (1, "yellow"), (5, "red")),
          "Clientes que llegarán a la sucursal sin estar en la agenda (rango visible)", 0, BARGAUGE, {"min": 0}),

    panel("timeseries", "Pagos por resultado (por minuto)", 0, 17, 12, 8,
          [q("sum by (resultado) (rate(pagos_total[2m])) * 60", "{{resultado}}")],
          "suffix: pagos/min", None, "Aprobados en verde, rechazados en naranjo, errores en rojo",
          1, LEYENDA, {**serie_temporal("pagos por minuto", False, apilado=True, barras=True), "min": 0},
          overrides=[{"matcher": {"id": "byName", "options": n},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
                     for n, c in (("aprobado", "green"), ("rechazado", "orange"), ("error", "red"))]),
    panel("timeseries", "Oportunidades comerciales: creadas vs. asignadas a un cliente (por minuto)", 12, 17, 12, 8,
          [q("sum(rate(oportunidades_creadas_total[2m])) * 60", "Creadas"),
           q("sum(rate(oportunidades_vinculadas_total[2m])) * 60", "Con cliente asignado", "B")],
          "suffix: oport./min", None, "Si se separan, los vendedores no ven a sus clientes (crm_huerfano)",
          1, LEYENDA, {**serie_temporal("oportunidades por minuto", False), "min": 0}),
]

# =============================================================================
# 3. COSTOS Y PERDIDAS · audiencia: gerencia general y finanzas
# =============================================================================
_id = 0
PERD_AGENDA = "clamp_min(sum(increase(agendamientos_solicitados_total[$__range])) - sum(increase(agendamientos_confirmados_total[$__range])), 0) * 279720"
PERD_CRM = "clamp_min(sum(increase(oportunidades_creadas_total[$__range])) - sum(increase(oportunidades_vinculadas_total[$__range])), 0) * 186480"
PERD_PAGOS = ('clamp_min(sum(increase(pagos_total{resultado=~"rechazado|error"}[$__range])) '
              "- 0.04 * sum(increase(pagos_total[$__range])), 0) * 0.22 * 1132200")
PERD_TOTAL = f"(({PERD_AGENDA}) + ({PERD_CRM}) + ({PERD_PAGOS})) / 1e6"
COSTO_RANGO = f"vector({COSTO_OBS_CLP_MES / 43200:.4f}) * $__range_s / 60"   # CLP/min x minutos (~4,6 CLP/min)

costos = [
    texto("¿Cuánto dinero estamos perdiendo y cuánto cuesta evitarlo?",
          "**Audiencia: Gerencia General y Finanzas.** Pérdida = eventos perdidos × valor esperado del post-mortem (§4.2): "
          "visita no guardada **$279.720** · oportunidad sin cliente **$186.480** · pago fallido sobre el 4 % normal × 22 % de abandono × **$1.132.200**. "
          f"**Rojo** = la pérdida ya supera lo que cuesta **un mes completo** de observabilidad (≈ ${COSTO_OBS_CLP_MES:,.0f}).".replace(",", "."),
          0, 0, 24, 3),
    panel("stat", "Pérdida estimada en el período visible", 0, 3, 8, 7,
          [q(PERD_TOTAL, "Pérdida total estimada", instant=True)],
          "suffix: MM CLP", UMB_PERDIDA, "Millones de pesos de margen esperado perdido en el rango de tiempo seleccionado",
          1, {**STAT, "graphMode": "none"}),
    panel("stat", "Costo de la observabilidad en el mismo período", 8, 3, 8, 7,
          [q(COSTO_RANGO, "Costo plataforma de observabilidad", instant=True)],
          "suffix: CLP", pasos((None, "blue")),
          f"USD {COSTO_OBS_USD_MES}/mes (CloudWatch + EC2 de monitoreo + EBS + alarmas) prorrateado al rango visible: ~4,6 pesos por minuto",
          0, {**STAT, "colorMode": "value", "graphMode": "none"}),
    panel("stat", "Pérdida de este incidente / costo ANUAL de observabilidad", 16, 3, 8, 7,
          [q(f"({PERD_TOTAL}) / {COSTO_OBS_MM_ANUAL}", "veces", instant=True)],
          "x", pasos((None, "green"), (0.5, "yellow"), (1, "red")),
          f"Cuántos años de observabilidad (≈ {COSTO_OBS_MM_ANUAL} MM CLP/año) paga la pérdida de este evento. > 1 = la inversión ya se justificó",
          1, {**STAT, "graphMode": "none"}),

    panel("timeseries", "Ritmo de pérdida por plataforma (millones de CLP por minuto)", 0, 10, 14, 9,
          [q("andys:perdida_clp_por_minuto:agenda / 1e6", "Agenda: visitas no guardadas"),
           q("andys:perdida_clp_por_minuto:crm / 1e6", "CRM: oportunidades sin cliente", "B"),
           q("andys:perdida_clp_por_minuto:pagos / 1e6", "Pagos: reservas perdidas", "C")],
          "suffix: MM CLP/min", pasos((None, "green"), (COSTO_OBS_MM_MES, "red")),
          "Línea roja = costo de un mes de observabilidad. Cada minuto sobre ella se pierde más que un mes de la solución",
          2, LEYENDA, {**serie_temporal("MM CLP por minuto", True, apilado=True), "min": 0},
          overrides=[{"matcher": {"id": "byName", "options": n},
                      "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
                     for n, c in (("Agenda: visitas no guardadas", "red"), ("CRM: oportunidades sin cliente", "purple"),
                                  ("Pagos: reservas perdidas", "orange"))]),
    panel("piechart", "¿Dónde se concentra la pérdida?", 14, 10, 10, 9,
          [q(f"({PERD_AGENDA}) / 1e6", "Agenda", instant=True),
           q(f"({PERD_CRM}) / 1e6", "CRM", "B", instant=True),
           q(f"({PERD_PAGOS}) / 1e6", "Pagos", "C", instant=True)],
          "suffix: MM CLP", None, "Composición de la pérdida del rango visible", 1,
          {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
           "pieType": "donut", "displayLabels": ["name", "percent"],
           "legend": {"displayMode": "table", "placement": "right", "values": ["value", "percent"]}},
          {"color": {"mode": "palette-classic"}}),

    panel("bargauge", "Pérdida por visitas no guardadas, por sucursal", 0, 19, 10, 8,
          [q("sum by (sucursal) (clamp_min(increase(agendamientos_solicitados_total[$__range]) - increase(agendamientos_confirmados_total[$__range]), 0)) * 279720 / 1e6",
             "{{sucursal}}", instant=True)],
          "suffix: MM CLP", pasos((None, "green"), (0.0001, "yellow"), (COSTO_OBS_MM_MES, "red")),
          "Para priorizar el recontacto de clientes por sucursal", 1, BARGAUGE, {"min": 0}),
    panel("table", "Inversión anual en observabilidad vs. pérdida del incidente real (post-mortem)", 10, 19, 14, 8,
          [q(f'label_replace(vector({COSTO_OBS_MM_ANUAL}), "concepto", "1. Costo anual de la observabilidad propuesta", "", "")', "", "A", True),
           q('label_replace(vector(154.84344), "concepto", "2. Pérdida directa INC-2026-1114 (14-nov)", "", "")', "", "B", True),
           q('label_replace(vector(95.95), "concepto", "3. Pérdida evitable, escenario conservador (proyección)", "", "")', "", "C", True)],
          "suffix: MM CLP", pasos((None, "blue")),
          "Fuente: POST-MORTEM §4.3 y finops/proyeccion_financiera.py (README §4.6)", 2,
          {"showHeader": True, "cellHeight": "md"},
          {"custom": {"align": "auto", "cellOptions": {"type": "color-text"}}},
          transformations=[{"id": "merge"}, {"id": "organize", "options": {
              "excludeByName": {"Time": True}, "renameByName": {"concepto": "Concepto", "Value": "Millones de CLP"}}}]),

    panel("timeseries", "Costo real de API de CloudWatch: PutMetricData (USD cada 5 min)", 0, 27, 24, 7,
          [{"refId": "m1", "datasource": CW, "queryMode": "Metrics", "region": "us-east-1",
            "namespace": "AWS/Usage", "metricName": "CallCount", "statistic": "Sum", "period": "300",
            "dimensions": {"Service": "CloudWatch", "Type": "API", "Resource": "PutMetricData", "Class": "None"},
            "hide": True, "id": "m1", "matchExact": True, "metricQueryType": 0, "metricEditorMode": 0},
           {"refId": "e1", "datasource": CW, "queryMode": "Metrics", "region": "us-east-1",
            "expression": "(m1/1000)*0.01", "id": "e1", "label": "Costo USD PutMetricData",
            "metricQueryType": 0, "metricEditorMode": 1}],
          "currencyUSD", pasos((None, "green"), (0.00015, "red")),
          "Mismo cálculo y umbral de la alarma FinOps de la EP4 (AWS/Usage + Metric Math). Datasource CloudWatch con el rol LabRole",
          5, LEYENDA, serie_temporal("USD por 5 min"), datasource=CW),
]

DASHBOARDS = {
    "01-infraestructura.json": dashboard(
        "andys-infra", "AndysMotors · 1 · Infraestructura (equipo técnico)",
        "RED por plataforma, dependencias y USE de la EC2", infra, ["andysmotors", "eft", "infraestructura"]),
    "02-negocio.json": dashboard(
        "andys-negocio", "AndysMotors · 2 · Negocio (gerencia comercial)",
        "Agendamientos, oportunidades y pagos en lenguaje ejecutivo", negocio, ["andysmotors", "eft", "negocio"]),
    "03-costos-perdidas.json": dashboard(
        "andys-costos", "AndysMotors · 3 · Costos y Pérdidas (gerencia y finanzas)",
        "Pérdida estimada en CLP en tiempo real vs. costo de la observabilidad", costos,
        ["andysmotors", "eft", "finops"]),
}

if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, d in DASHBOARDS.items():
        (SALIDA / nombre).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        tipos = sorted({p["type"] for p in d["panels"] if p["type"] != "text"})
        print(f"{nombre}: {len([p for p in d['panels'] if p['type'] != 'text'])} paneles · tipos: {', '.join(tipos)}")
