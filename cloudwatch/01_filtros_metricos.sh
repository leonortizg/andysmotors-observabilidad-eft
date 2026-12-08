#!/bin/bash
# =============================================================================
# 01_filtros_metricos.sh - Metricas personalizadas desde los logs · EFT
# -----------------------------------------------------------------------------
# Ejecutar en AWS CloudShell (us-east-1). Usa las credenciales temporales del
# rol del laboratorio: no hay llaves en este archivo.
#
# Convierte eventos de los logs JSON de las 6 plataformas (Log Group
# /andysmotors/plataformas, enviados por el CloudWatch Agent) en metricas del
# namespace "AndysMotors". Son la base de la alarma de negocio (AC-5) y del
# dashboard unificado (AC-4).
#
# IMPORTANTE: un filtro solo cuenta los eventos que llegan DESPUES de crearlo.
# Ejecutar este script ANTES de lanzar simular_incidente.py.
# put-metric-filter es idempotente: re-ejecutarlo actualiza, no duplica.
# =============================================================================
set -euo pipefail
REGION=us-east-1
LG=/andysmotors/plataformas      # Log Group de la EP3 (un stream por plataforma)
NS=AndysMotors                   # namespace propio de las metricas de negocio

filtro () {  # $1 nombre del filtro · $2 patron · $3 transformacion JSON
  aws logs put-metric-filter --region "$REGION" --log-group-name "$LG" \
    --filter-name "$1" --filter-pattern "$2" --metric-transformations "$3"
  echo "  OK  $1"
}

echo "== Filtros metricos sobre $LG =="

# --- AC-5: el evento que nadie leia el 14-nov (agenda_silenciosa) -----------
# Se conserva el filtro de la EP3 SIN dimensiones: la alarma
# AndysMotors-Agenda-Silenciosa depende exactamente de esta metrica.
# defaultValue 0 = publica 0 cuando no hay eventos (la alarma no queda en
# INSUFFICIENT_DATA y el grafico no tiene huecos).
filtro Filtro-Agendamientos-Descartados \
  '{ $.mensaje = "agendamiento descartado sin persistir" }' \
  "metricName=AgendamientosDescartados,metricNamespace=$NS,metricValue=1,defaultValue=0,unit=Count"

# Misma senal, con la sucursal como dimension (5 valores: baja cardinalidad).
# Permite priorizar el recontacto por sucursal en el dashboard.
# (Una metrica con dimensiones no admite defaultValue.)
filtro Filtro-Agendamientos-Descartados-Sucursal \
  '{ $.mensaje = "agendamiento descartado sin persistir" }' \
  "metricName=AgendamientosDescartadosPorSucursal,metricNamespace=$NS,metricValue=1,unit=Count,dimensions={Sucursal=\$.sucursal}"

# --- crm_huerfano ---------------------------------------------------------------
filtro Filtro-Oportunidades-Sin-Cliente \
  '{ $.mensaje = "oportunidad creada sin cliente asociado" }' \
  "metricName=OportunidadesSinCliente,metricNamespace=$NS,metricValue=1,defaultValue=0,unit=Count"

# --- gateway_rechazos: pagos solicitados y fallidos (402 rechazo / 502 error) ---
# Con ambas metricas se calcula en CloudWatch el % de pagos fallidos (Metric
# Math) y se compara contra el 4 % normal del post-mortem.
filtro Filtro-Pagos-Solicitados \
  '{ ($.servicio = "pagos") && ($.mensaje = "peticion atendida") && ($.metodo = "POST") && ($.ruta = "/api/pagos") }' \
  "metricName=PagosSolicitados,metricNamespace=$NS,metricValue=1,defaultValue=0,unit=Count"

filtro Filtro-Pagos-Fallidos \
  '{ ($.servicio = "pagos") && ($.mensaje = "peticion atendida") && ($.metodo = "POST") && ($.ruta = "/api/pagos") && (($.status = 402) || ($.status = 502)) }' \
  "metricName=PagosFallidos,metricNamespace=$NS,metricValue=1,defaultValue=0,unit=Count"

# --- gateway_lento / db_lenta: latencia de cada peticion, por plataforma ---------
# metricValue = $.duracion_ms: CloudWatch guarda la distribucion y permite la
# estadistica p95 (ExtendedStatistic) sobre una metrica creada desde logs.
# Se excluyen /metrics y /health (trafico de monitoreo, no de clientes).
filtro Filtro-Latencia-Peticiones \
  '{ ($.mensaje = "peticion atendida") && ($.ruta != "/metrics") && ($.ruta != "/health") }' \
  "metricName=LatenciaPeticionMs,metricNamespace=$NS,metricValue=\$.duracion_ms,unit=Milliseconds,dimensions={Servicio=\$.servicio}"

# --- Errores tecnicos (contexto para el equipo de soporte) ------------------------
filtro Filtro-Timeouts-Dependencias \
  '{ $.mensaje = "timeout llamando a una dependencia" }' \
  "metricName=TimeoutsDependencia,metricNamespace=$NS,metricValue=1,defaultValue=0,unit=Count"

filtro Filtro-Errores-Aplicacion \
  '{ $.nivel = "error" }' \
  "metricName=ErroresAplicacion,metricNamespace=$NS,metricValue=1,defaultValue=0,unit=Count"

echo
echo "== Verificacion =="
aws logs describe-metric-filters --region "$REGION" --log-group-name "$LG" \
  --query 'metricFilters[].[filterName, metricTransformations[0].metricName]' --output table
