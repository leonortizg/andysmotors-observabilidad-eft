#!/usr/bin/env python3
"""Proyeccion financiera de la observabilidad vs. perdidas evitables (AC-7).

Fuente de las perdidas: POST-MORTEM.md §4 (INC-2026-1114). Fuente de los costos:
precios de lista de AWS us-east-1 y la estimacion B de AWS Pricing Calculator
de la EP4. Todo el calculo es reproducible:

    python3 finops/proyeccion_financiera.py          # imprime tablas Markdown

Modelo: la perdida de cada falla es proporcional a los minutos que estuvo
activa sin mitigar. Con la solucion, cada falla dura:
    deteccion (alarma)  +  reconocimiento (MTTA)  +  mitigacion
en vez de su ventana real del 14-nov. Se evaluan dos escenarios.
"""

TC = 950  # CLP por USD (POST-MORTEM §4.2)

# ---------------------------------------------------------------------------
# 1. Costo de la plataforma de observabilidad (produccion, USD/mes)
# ---------------------------------------------------------------------------
COSTOS_USD_MES = [
    ("CloudWatch: metricas, logs (30 d), 3 dashboards, alarmas · estimacion B EP4", 170.75),
    ("EC2 t3.medium dedicada a Prometheus + Grafana (0,0416 USD/h × 730 h)", round(0.0416 * 730, 2)),
    ("EBS gp3 50 GB para la TSDB de Prometheus (0,08 USD/GB-mes)", 50 * 0.08),
    ("Filtros metricos EFT: 8 metricas + 11 series con dimension (0,30 USD c/u)", round(19 * 0.30, 2)),
    ("5 alarmas estandar EFT (0,10 USD c/u)", 5 * 0.10),
    ("Amazon SNS: notificaciones por correo (primeras 1.000/mes gratis)", 0.0),
]
IMPLEMENTACION_HORAS = 80          # 2 semanas de un ingeniero (una sola vez)
COSTO_HORA_CLP = 25_000            # mismo valor hora del post-mortem §4.3

costo_usd_mes = round(sum(v for _, v in COSTOS_USD_MES), 2)
costo_clp_anual = costo_usd_mes * 12 * TC
implementacion_clp = IMPLEMENTACION_HORAS * COSTO_HORA_CLP
costo_anio1_clp = costo_clp_anual + implementacion_clp

# ---------------------------------------------------------------------------
# 2. Perdidas del incidente real (POST-MORTEM §4.3)
# ---------------------------------------------------------------------------
V_AGENDA, V_OPORT, V_RESERVA = 279_720, 186_480, 1_132_200
# (nombre, minutos reales sin mitigar, perdida de ventas CLP)
FALLAS = {
    "agenda": (278, 272 * V_AGENDA),   # 10:12-14:50 · 272 agendamientos no recuperados
    "crm":    (145, 65 * V_OPORT),     # 12:10-14:35 · 65 oportunidades nunca recontactadas
    "pagos":  (160, 47 * V_RESERVA),   # 11:40-14:20 · 47 reservas abandonadas
}
# Costos operativos que escalan con el volumen de clientes afectados (agenda)
OPERATIVOS = {"Sala de crisis": 825_000, "Call center de recontacto": 1_900_000,
              "Compensacion a clientes (214 × 50.000)": 10_700_000}
PERDIDA_REAL = sum(p for _, p in FALLAS.values()) + sum(OPERATIVOS.values())
assert PERDIDA_REAL == 154_843_440, PERDIDA_REAL   # cuadra con el post-mortem

# ---------------------------------------------------------------------------
# 3. Escenarios con la solucion (minutos de exposicion por falla)
#    deteccion 5 min = SLO de deteccion de la EP1 (las alarmas de la EFT
#    detectan en 1-3 min; ver tabla de tiempos de deteccion del README)
#    MTTA 15 min = el mismo del post-mortem
# ---------------------------------------------------------------------------
ESCENARIOS = {
    # Mitigacion = lo que tardo cada accion DESPUES de declarar el Nivel 1
    # el 14-nov (13:35): rollback 75, CRM 60, proveedor 45 min. Conservador
    # porque esas acciones se hicieron en serie y con la sala ya saturada.
    "Conservador": {"agenda": 5 + 15 + 75, "crm": 5 + 15 + 60, "pagos": 5 + 15 + 45},
    # Mitigacion esperada con alerta especifica y runbook: rollback 15 min,
    # reactivar vinculacion 15 min, escalar al proveedor 30 min.
    "Esperado": {"agenda": 5 + 15 + 15, "crm": 5 + 15 + 15, "pagos": 5 + 15 + 30},
}


def evaluar(exposicion):
    filas, residual = [], 0
    for f, (min_real, perdida) in FALLAS.items():
        frac = min(exposicion[f] / min_real, 1)
        filas.append((f, min_real, exposicion[f], perdida, perdida * frac))
        residual += perdida * frac
    frac_agenda = min(exposicion["agenda"] / FALLAS["agenda"][0], 1)
    residual += sum(OPERATIVOS.values()) * frac_agenda
    return filas, residual


def clp(x):
    return f"{x:,.0f}".replace(",", ".")


if __name__ == "__main__":
    print("### Costo de la observabilidad propuesta (produccion)\n")
    print("| Componente | USD/mes |\n|---|---:|")
    for n, v in COSTOS_USD_MES:
        print(f"| {n} | {v:,.2f} |")
    print(f"| **Total mensual** | **{costo_usd_mes:,.2f}** |")
    print(f"\n- Anual: USD {costo_usd_mes * 12:,.2f} = **CLP {clp(costo_clp_anual)}**")
    print(f"- Implementacion (una vez): {IMPLEMENTACION_HORAS} h × CLP {clp(COSTO_HORA_CLP)} = CLP {clp(implementacion_clp)}")
    print(f"- **Costo año 1: CLP {clp(costo_anio1_clp)}** (USD {costo_anio1_clp / TC:,.0f})\n")

    print("### Perdida evitable frente a un incidente como INC-2026-1114\n")
    print("| Escenario | Exposicion agenda / CRM / pagos (min) | Perdida residual CLP | Perdida evitada CLP | ROI año 1 | Recupero |")
    print("|---|---|---:|---:|---:|---|")
    resultados = {}
    for nombre, exp in ESCENARIOS.items():
        _, residual = evaluar(exp)
        evitada = PERDIDA_REAL - residual
        roi = (evitada - costo_anio1_clp) / costo_anio1_clp
        dias = costo_anio1_clp / evitada * 365  # si ocurre 1 incidente al año
        resultados[nombre] = evitada
        print(f"| {nombre} | {exp['agenda']} / {exp['crm']} / {exp['pagos']} | {clp(residual)} | "
              f"**{clp(evitada)}** | {clp(roi * 100)} % | {dias:.1f} dias |")

    print("\n### Detalle por falla (escenario conservador)\n")
    print("| Falla | Min. reales | Min. con la solucion | Perdida real CLP | Perdida residual CLP |")
    print("|---|---:|---:|---:|---:|")
    filas, _ = evaluar(ESCENARIOS["Conservador"])
    for f, mr, me, pr, pres in filas:
        print(f"| {f} | {mr} | {me} | {clp(pr)} | {clp(pres)} |")

    agenda_min = FALLAS["agenda"][1] / FALLAS["agenda"][0]
    print(f"\n- Perdida por minuto de `agenda_silenciosa`: CLP {clp(agenda_min)}")
    print(f"- Minutos de agenda silenciosa que pagan **un año** de observabilidad: "
          f"**{costo_clp_anual / agenda_min:.1f} min**")
    print(f"- Punto de equilibrio: basta evitar el {costo_anio1_clp / PERDIDA_REAL * 100:.1f} % "
          f"de la perdida de UN incidente para pagar el año 1.")
    print(f"\n<!-- valores para Grafana: costo_usd_mes={costo_usd_mes} "
          f"evitada_conservador_MM={resultados['Conservador'] / 1e6:.2f} -->")
