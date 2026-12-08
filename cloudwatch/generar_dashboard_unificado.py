#!/usr/bin/env python3
"""Genera cloudwatch/dashboard_unificado.json (cuerpo del dashboard de CloudWatch).

El JSON queda con dos marcadores que 03_dashboard_unificado.sh reemplaza:
__INSTANCIA__ (ID de la EC2) y __CUENTA__ (ID de la cuenta de AWS).

Estructura (de arriba hacia abajo = de lo ejecutivo a lo tecnico):
  1. Estado de las 5 alarmas (semaforo de lo que se notifico a soporte)
  2. Contadores del periodo (eventos de negocio perdidos)
  3. Agenda: solicitados vs confirmados  |  % de pagos fallidos (Metric Math)
  4. Latencia p95 por plataforma (desde logs) | descartados por sucursal
  5. Logs Insights: eventos criticos, p95 por plataforma, perdidas por sucursal
  6. Infraestructura EC2 | costo de la API de CloudWatch (FinOps)
"""
import json
from pathlib import Path

R = "us-east-1"
NS = "AndysMotors"
SERVICIOS = ["web", "stock", "agenda", "crm", "pagos", "gateway"]
SUCURSALES = ["Santiago Centro", "Providencia", "Maipu", "Concepcion", "Vina del Mar"]
ALARMAS = ["AndysMotors-Agenda-Silenciosa", "AndysMotors-CRM-Oportunidades-Sin-Cliente",
           "AndysMotors-Pagos-Rechazos-Anomalos", "AndysMotors-Pagos-Latencia-p95",
           "AndysMotors-BD-Degradacion-Latencia"]
LG = "SOURCE '/andysmotors/plataformas'"


def w(tipo, x, y, ancho, alto, props):
    return {"type": tipo, "x": x, "y": y, "width": ancho, "height": alto, "properties": props}


widgets = [
    w("text", 0, 0, 24, 2, {"markdown":
        "# Andys Motors · INC-2026-1114 · Dashboard unificado de observabilidad\n"
        "Logs de las **6 plataformas** centralizados en `/andysmotors/plataformas` → filtros métricos (namespace `AndysMotors`) → "
        "alarmas → **SNS `andysmotors-alertas`** → correo a soporte. SLO: éxito de negocio ≥ 99 % · p95 ≤ 2 s · disponibilidad ≥ 99,5 %."}),

    w("alarm", 0, 2, 24, 3, {"title": "Semáforo: alarmas notificadas a soporte por SNS",
        "alarms": [f"arn:aws:cloudwatch:{R}:__CUENTA__:alarm:{a}" for a in ALARMAS],
        "sortBy": "stateUpdatedTimestamp"}),

    w("metric", 0, 5, 24, 4, {"title": "Eventos de negocio perdidos en el período seleccionado (conteo)",
        "view": "singleValue", "region": R, "stat": "Sum", "period": 60, "setPeriodToTimeRange": True,
        "sparkline": True, "metrics": [
            [NS, "AgendamientosDescartados", {"label": "Visitas confirmadas NO guardadas"}],
            [NS, "OportunidadesSinCliente", {"label": "Oportunidades sin cliente"}],
            [NS, "PagosFallidos", {"label": "Pagos rechazados o con error"}],
            [NS, "TimeoutsDependencia", {"label": "Timeouts entre plataformas"}],
            [NS, "ErroresAplicacion", {"label": "Errores de aplicación (log nivel error)"}]]}),

    w("metric", 0, 9, 12, 7, {"title": "Agenda: visitas solicitadas vs. guardadas en BD (por minuto)",
        "view": "timeSeries", "region": R, "period": 60, "stat": "Sum",
        "yAxis": {"left": {"label": "visitas/min", "showUnits": False, "min": 0},
                  "right": {"label": "descartadas/min", "showUnits": False, "min": 0}},
        "metrics": [
            ["AndysMotors/Negocio", "agendamientos_solicitados_total", "servicio", "agenda",
             {"label": "Solicitadas (Prometheus vía CW Agent EMF)", "color": "#1f77b4"}],
            ["AndysMotors/Negocio", "agendamientos_confirmados_total", "servicio", "agenda",
             {"label": "Guardadas en BD", "color": "#2ca02c"}],
            [NS, "AgendamientosDescartados", {"label": "Descartadas sin persistir (log)", "color": "#d62728", "yAxis": "right"}]]}),

    w("metric", 12, 9, 12, 7, {"title": "Pagos fallidos sobre el total (%) · normal 4 %, alarma > 10 %",
        "view": "timeSeries", "region": R, "period": 60,
        "yAxis": {"left": {"label": "% de pagos", "showUnits": False, "min": 0, "max": 100}},
        "annotations": {"horizontal": [
            {"label": "Normal 4 %", "value": 4, "color": "#2ca02c"},
            {"label": "Umbral de alarma 10 %", "value": 10, "color": "#d62728", "fill": "above"}]},
        "metrics": [
            [NS, "PagosFallidos", {"id": "f", "stat": "Sum", "visible": False}],
            [NS, "PagosSolicitados", {"id": "t", "stat": "Sum", "visible": False}],
            [{"expression": "IF(t > 0, 100 * f / t, 0)", "label": "% pagos fallidos", "id": "pct", "color": "#ff7f0e"}]]}),

    w("metric", 0, 16, 12, 7, {"title": "Latencia p95 por plataforma (ms, desde los logs)",
        "view": "timeSeries", "region": R, "period": 60, "stat": "p95",
        "yAxis": {"left": {"label": "milisegundos (p95)", "showUnits": False, "min": 0}},
        "annotations": {"horizontal": [
            {"label": "SLO 2 s", "value": 2000, "color": "#ff7f0e"},
            {"label": "SLA 3 s", "value": 3000, "color": "#d62728", "fill": "above"},
            {"label": "Alerta BD 500 ms", "value": 500, "color": "#bcbd22"}]},
        "metrics": [[NS, "LatenciaPeticionMs", "Servicio", s, {"label": s}] for s in SERVICIOS]}),

    w("metric", 12, 16, 12, 7, {"title": "Visitas confirmadas NO guardadas, por sucursal (período)",
        "view": "bar", "region": R, "stat": "Sum", "period": 60, "setPeriodToTimeRange": True,
        "yAxis": {"left": {"label": "clientes", "showUnits": False, "min": 0}},
        "metrics": [[NS, "AgendamientosDescartadosPorSucursal", "Sucursal", s, {"label": s}] for s in SUCURSALES]}),

    w("log", 0, 23, 24, 6, {"title": "Logs Insights · Últimos eventos críticos (warn/error) de las 6 plataformas",
        "region": R, "view": "table",
        "query": f"{LG} | fields @timestamp, servicio, nivel, mensaje, sucursal, destino, request_id\n"
                 "| filter nivel in [\"warn\", \"error\"] and mensaje != \"escenario de falla modificado\"\n"
                 "| sort @timestamp desc | limit 50"}),

    w("log", 0, 29, 12, 6, {"title": "Logs Insights · Latencia p95 por plataforma (ms, por minuto)",
        "region": R, "view": "timeSeries", "stacked": False,
        "query": f"{LG} | filter mensaje = \"peticion atendida\" and ruta != \"/metrics\" and ruta != \"/health\"\n"
                 "| stats pct(duracion_ms, 95) as p95_ms by bin(1m), servicio"}),

    w("log", 12, 29, 12, 6, {"title": "Logs Insights · Pérdida estimada por sucursal (CLP, visitas × 279.720)",
        "region": R, "view": "bar",
        "query": f"{LG} | filter mensaje = \"agendamiento descartado sin persistir\"\n"
                 "| stats count(*) * 279720 as perdida_clp by sucursal | sort perdida_clp desc"}),

    w("metric", 0, 35, 12, 6, {"title": "Infraestructura EC2: CPU y memoria (%) · lo único que se miraba el 14-nov",
        "view": "timeSeries", "region": R, "period": 60, "stat": "Average",
        "yAxis": {"left": {"label": "%", "showUnits": False, "min": 0, "max": 100}},
        "annotations": {"horizontal": [{"label": "Alarma histórica CPU 80 %", "value": 80, "color": "#d62728"}]},
        "metrics": [
            ["AWS/EC2", "CPUUtilization", "InstanceId", "__INSTANCIA__", {"label": "CPU EC2"}],
            ["CWAgent", "mem_used_percent", "InstanceId", "__INSTANCIA__", {"label": "Memoria (CW Agent)"}]]}),

    w("metric", 12, 35, 12, 6, {"title": "FinOps · Costo de la API PutMetricData (USD cada 5 min)",
        "view": "timeSeries", "region": R, "period": 300,
        "yAxis": {"left": {"label": "USD", "showUnits": False, "min": 0}},
        "annotations": {"horizontal": [{"label": "Umbral alarma FinOps EP4 (USD 0,00015)", "value": 0.00015, "color": "#d62728"}]},
        "metrics": [
            ["AWS/Usage", "CallCount", "Type", "API", "Resource", "PutMetricData", "Service", "CloudWatch", "Class", "None",
             {"id": "m1", "stat": "Sum", "visible": False}],
            [{"expression": "(m1/1000)*0.01", "label": "Costo USD PutMetricData", "id": "e1"}]]}),
]

cuerpo = {"start": "-PT3H", "periodOverride": "inherit", "widgets": widgets}
salida = Path(__file__).parent / "dashboard_unificado.json"
salida.write_text(json.dumps(cuerpo, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"{salida.name}: {len(widgets)} widgets")
