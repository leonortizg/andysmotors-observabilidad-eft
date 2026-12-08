#!/bin/bash
# =============================================================================
# 02_alarmas_sns.sh - Alarmas operativas con notificacion a soporte (AC-5)
# -----------------------------------------------------------------------------
# Ejecutar en AWS CloudShell (us-east-1) DESPUES de 01_filtros_metricos.sh.
# Reutiliza el topico SNS de la EP3 "andysmotors-alertas" (suscripcion por
# correo ya confirmada). Si no existe, lo crea y suscribe el correo indicado.
#
# Cada alarma:
#   - esta ligada a una metrica PERSONALIZADA del namespace AndysMotors,
#   - notifica a soporte al pasar a ALARM y tambien al volver a OK (cierre),
#   - trata los datos faltantes como "no infractor" (fuera de horario no hay
#     trafico: sin eventos no debe haber alarma falsa),
#   - lleva la taxonomia de etiquetas FinOps de la EP4.
#
# Uso:  CORREO=usuario@duocuc.cl bash 02_alarmas_sns.sh
# =============================================================================
set -euo pipefail
REGION=us-east-1
NS=AndysMotors
TOPICO=andysmotors-alertas
CORREO=${CORREO:-}

CUENTA=$(aws sts get-caller-identity --query Account --output text)
SNS_ARN=arn:aws:sns:$REGION:$CUENTA:$TOPICO

# --- 1. Topico SNS (idempotente: create-topic devuelve el ARN si ya existe) ------
aws sns create-topic --region $REGION --name $TOPICO \
  --tags Key=Entorno,Value=Laboratorio Key=Responsable,Value=equipo-sre \
         Key=CentroDeCostos,Value=CC-TI-OBS-001 Key=Proyecto,Value=AndysMotors-Observabilidad \
         Key=Plataforma,Value=transversal >/dev/null
echo "Topico: $SNS_ARN"
if [ -n "$CORREO" ]; then
  YA=$(aws sns list-subscriptions-by-topic --region $REGION --topic-arn "$SNS_ARN" \
        --query "Subscriptions[?Endpoint=='$CORREO'].SubscriptionArn" --output text)
  if [ -z "$YA" ]; then
    aws sns subscribe --region $REGION --topic-arn "$SNS_ARN" --protocol email --notification-endpoint "$CORREO" >/dev/null
    echo "Suscripcion creada para $CORREO: CONFIRMAR desde el correo antes de simular."
  else
    echo "Suscripcion de $CORREO: $YA"
  fi
fi

TAGS_BASE="Key=Entorno,Value=Laboratorio Key=Responsable,Value=equipo-sre Key=CentroDeCostos,Value=CC-TI-OBS-001 Key=Proyecto,Value=AndysMotors-Observabilidad"

# --- 2. Alarmas sobre metricas simples -------------------------------------------
alarma () {  # nombre plataforma descripcion metrica estadistica|p95 umbral comparador periodos_evaluados periodos_para_alarmar [dimension]
  local nombre=$1 plat=$2 desc=$3 metrica=$4 est=$5 umbral=$6 comp=$7 eval=$8 dp=$9 dim=${10:-}
  local stat_arg=(--statistic "$est")
  [[ $est == p* ]] && stat_arg=(--extended-statistic "$est")
  local dim_arg=()
  [ -n "$dim" ] && dim_arg=(--dimensions "$dim")
  aws cloudwatch put-metric-alarm --region $REGION \
    --alarm-name "$nombre" --alarm-description "$desc" \
    --namespace $NS --metric-name "$metrica" "${dim_arg[@]}" "${stat_arg[@]}" \
    --period 60 --evaluation-periods "$eval" --datapoints-to-alarm "$dp" \
    --threshold "$umbral" --comparison-operator "$comp" \
    --treat-missing-data notBreaching \
    --alarm-actions "$SNS_ARN" --ok-actions "$SNS_ARN" \
    --tags $TAGS_BASE Key=Plataforma,Value="$plat"
  echo "  OK  $nombre"
}

echo "== Alarmas =="

# (1) ALARMA PRINCIPAL (AC-5) · agenda_silenciosa
# Umbral >= 1 en 1 minuto, 1 de 1: tolerancia cero. El evento "agendamiento
# descartado sin persistir" NO existe en operacion normal; cada uno es un
# cliente con confirmacion que la sucursal no espera (CLP 279.720 de margen
# esperado, mas que todo el costo diario de la observabilidad). Detecta en
# ~1-3 min (envio del agente + periodo de 60 s) frente a 3 h 08 min del 14-nov.
alarma AndysMotors-Agenda-Silenciosa agenda \
  "CRITICA · Agenda confirma visitas que NO guarda (SLO exito >= 99 %, SLA >= 98 %). Revisar despliegue de Agenda y hacer rollback. Runbook: README §4.4" \
  AgendamientosDescartados Sum 1 GreaterThanOrEqualToThreshold 1 1

# (2) crm_huerfano · misma logica: el evento no existe en operacion normal.
alarma AndysMotors-CRM-Oportunidades-Sin-Cliente crm \
  "CRITICA · Oportunidades creadas sin cliente: los vendedores no ven a sus clientes (CLP 186.480 c/u). Revisar proceso de vinculacion del CRM" \
  OportunidadesSinCliente Sum 1 GreaterThanOrEqualToThreshold 1 1

# (3) gateway_lento · p95 de pagos sobre el SLO de 2 s en 2 de 3 minutos.
# 2 de 3 evita alertar por un solo pago lento aislado.
alarma AndysMotors-Pagos-Latencia-p95 pagos \
  "ALTA · Latencia p95 de Pagos > 2.000 ms (SLO 2 s, SLA 3 s). Revisar latencia del proveedor externo" \
  LatenciaPeticionMs p95 2000 GreaterThanThreshold 3 2 Name=Servicio,Value=pagos

# (4) db_lenta · p95 de Stock (solo depende de la BD) sobre 500 ms en 2 de 3
# minutos. Linea base ~5 ms: 500 ms es 100 veces lo normal y el 25 % del
# presupuesto de latencia (SLO 2 s): alerta ANTES de romper el SLO.
alarma AndysMotors-BD-Degradacion-Latencia transversal \
  "ALTA · Latencia p95 de Stock > 500 ms (base ~5 ms): degradacion de la base de datos que afecta a todas las plataformas. Revisar consultas en la primaria" \
  LatenciaPeticionMs p95 500 GreaterThanThreshold 3 2 Name=Servicio,Value=stock

# (5) gateway_rechazos · % de pagos fallidos (Metric Math) > 10 % en 2 de 3 min.
# Normal 4 %: 10 % es 2,5 veces lo normal; con 45 % se dispara en 2 minutos.
aws cloudwatch put-metric-alarm --region $REGION \
  --alarm-name AndysMotors-Pagos-Rechazos-Anomalos \
  --alarm-description "CRITICA · Pagos fallidos > 10 % (normal 4 %). Escalar al proveedor de pagos: cada reserva perdida vale CLP 1.132.200" \
  --evaluation-periods 3 --datapoints-to-alarm 2 --threshold 10 \
  --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching \
  --alarm-actions "$SNS_ARN" --ok-actions "$SNS_ARN" \
  --tags $TAGS_BASE Key=Plataforma,Value=pagos \
  --metrics '[
    {"Id":"fallidos","ReturnData":false,"MetricStat":{"Metric":{"Namespace":"AndysMotors","MetricName":"PagosFallidos"},"Period":60,"Stat":"Sum"}},
    {"Id":"total","ReturnData":false,"MetricStat":{"Metric":{"Namespace":"AndysMotors","MetricName":"PagosSolicitados"},"Period":60,"Stat":"Sum"}},
    {"Id":"pct_fallidos","Label":"% pagos fallidos","ReturnData":true,"Expression":"IF(total > 0, 100 * fallidos / total, 0)"}
  ]'
echo "  OK  AndysMotors-Pagos-Rechazos-Anomalos"

echo
aws cloudwatch describe-alarms --region $REGION --alarm-name-prefix AndysMotors- \
  --query 'MetricAlarms[].[AlarmName,StateValue,Threshold]' --output table
