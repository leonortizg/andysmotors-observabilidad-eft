#!/usr/bin/env python3
"""Mide cuanto tardo la solucion en detectar cada falla del incidente simulado.

Cruza la BITACORA de simular_incidente.py (hora real de cada falla ON) con:
  1. Prometheus: primer instante en que la alerta correspondiente queda FIRING
     (serie ALERTS{alertstate="firing"}).
  2. CloudWatch: primer cambio a ALARM de la alarma correspondiente, leido del
     historial exportado con describe-alarm-history (opcional).

Solo usa la libreria estandar. Uso en la EC2 (Prometheus en localhost:9090):

    # (opcional) exportar el historial de alarmas, en CloudShell o en la EC2:
    aws cloudwatch describe-alarm-history --region us-east-1 \
        --alarm-name-prefix AndysMotors- --history-item-type StateUpdate \
        --max-items 200 --output json > historial_alarmas.json

    python3 scripts/medir_deteccion.py evidencias/bitacora/bitacora_incidente_*.csv \
        --historial historial_alarmas.json > evidencias/tiempos_deteccion.md
"""
import argparse
import csv
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

# escenario -> (alerta Prometheus, alarma CloudWatch)
MAPA = {
    "agenda_silenciosa": ("AgendaNoPersisteAgendamientos", "AndysMotors-Agenda-Silenciosa"),
    "db_lenta": ("DegradacionTransversalBD", "AndysMotors-BD-Degradacion-Latencia"),
    "gateway_lento": ("ProveedorPagosLento", "AndysMotors-Pagos-Latencia-p95"),
    "crm_huerfano": ("CRMOportunidadesSinCliente", "AndysMotors-CRM-Oportunidades-Sin-Cliente"),
    "gateway_rechazos": ("PagosFallidosSobreNormal", "AndysMotors-Pagos-Rechazos-Anomalos"),
}
# Minutos que paso cada falla sin detectar el 14-nov: desde su hora ON hasta
# la deteccion por el reclamo de Maipu (13:20). POST-MORTEM §3.
REAL_14NOV_MIN = {"agenda_silenciosa": 188, "db_lenta": 135, "gateway_lento": 100,
                  "crm_huerfano": 70, "gateway_rechazos": 50}


def leer_bitacora(ruta):
    eventos = {}
    with open(ruta, newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["tipo"] == "escenario" and fila["accion"] == "ON":
                t = datetime.fromisoformat(fila["hora_real_utc"].replace("Z", "+00:00"))
                eventos[fila["escenario"]] = (t, fila["hora_incidente"], fila["hora_real_local"])
    return eventos


def primer_firing(prom, alerta, desde, hasta):
    q = f'ALERTS{{alertname="{alerta}",alertstate="firing"}}'
    url = f"{prom}/api/v1/query_range?" + urllib.parse.urlencode({
        "query": q, "start": desde.timestamp(), "end": hasta.timestamp(), "step": "15"})
    try:
        datos = json.load(urllib.request.urlopen(url, timeout=10))["data"]["result"]
    except Exception:
        return None
    tiempos = [float(v[0]) for serie in datos for v in serie["values"]]
    return datetime.fromtimestamp(min(tiempos), timezone.utc) if tiempos else None


def primer_alarm(historial, alarma, desde):
    if not historial:
        return None
    candidatos = []
    for item in historial.get("AlarmHistoryItems", []):
        if item["AlarmName"] != alarma:
            continue
        datos = json.loads(item.get("HistoryData", "{}"))
        if datos.get("newState", {}).get("stateValue") != "ALARM":
            continue
        t = datetime.fromisoformat(item["Timestamp"].replace("Z", "+00:00"))
        if t >= desde:
            candidatos.append(t)
    return min(candidatos) if candidatos else None


def fmt(delta):
    if delta is None:
        return "no detectada"
    s = int(delta.total_seconds())
    return f"{s // 60} min {s % 60:02d} s"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bitacora")
    ap.add_argument("--prometheus", default="http://localhost:9090")
    ap.add_argument("--historial", help="JSON de describe-alarm-history (opcional)")
    a = ap.parse_args()

    eventos = leer_bitacora(a.bitacora)
    historial = json.load(open(a.historial)) if a.historial else None
    print("| Falla (escenario) | ON en la bitácora | Alerta Prometheus/Grafana | Detección Prometheus | "
          "Alarma CloudWatch + SNS | Detección CloudWatch | Sin detectar el 14-nov* |")
    print("|---|---|---|---:|---|---:|---:|")
    for esc, (alerta, alarma) in MAPA.items():
        if esc not in eventos:
            continue
        t0, hora_inc, local = eventos[esc]
        tp = primer_firing(a.prometheus, alerta, t0, t0 + timedelta(hours=1))
        tc = primer_alarm(historial, alarma, t0)
        dp = tp - t0 if tp else None
        dc = tc - t0 if tc else None
        txt_cw = fmt(dc) if historial else "(sin historial)"
        print(f"| `{esc}` | {local} ({hora_inc}) | `{alerta}` | {fmt(dp)} | `{alarma}` | {txt_cw} | "
              f"{REAL_14NOV_MIN[esc]} min |")
    print("\n\\* Minutos desde que la falla se encendió hasta la detección por el reclamo de la sucursal Maipú "
          "(13:20), con 0 alertas automáticas. Los tiempos de detección de la solución son minutos REALES de reloj: "
          "las ventanas de las alertas (rate 2m/5m, períodos de 60 s) no dependen de la velocidad de la simulación, "
          "así que en un incidente real la detección tardaría lo mismo.")


if __name__ == "__main__":
    main()
