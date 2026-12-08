#!/bin/bash
# =============================================================================
# 03_dashboard_unificado.sh - Dashboard unificado del incidente (AC-4)
# -----------------------------------------------------------------------------
# Ejecutar en AWS CloudShell (us-east-1) despues de 01 y 02.
# Crea/actualiza "AndysMotors-EFT-Incidente-Unificado" a partir de la plantilla
# dashboard_unificado.json, reemplazando el ID de la instancia y la cuenta.
#
#   INSTANCIA=i-0123456789abcdef0 bash 03_dashboard_unificado.sh
#
# Si no se indica INSTANCIA, se busca la EC2 con tag Name=andys-motors.
# =============================================================================
set -euo pipefail
REGION=us-east-1
NOMBRE=AndysMotors-EFT-Incidente-Unificado
DIR=$(cd "$(dirname "$0")" && pwd)

INSTANCIA=${INSTANCIA:-$(aws ec2 describe-instances --region $REGION \
  --filters Name=tag:Name,Values=andys-motors Name=instance-state-name,Values=running,stopped \
  --query 'Reservations[0].Instances[0].InstanceId' --output text)}
CUENTA=$(aws sts get-caller-identity --query Account --output text)
echo "Instancia: $INSTANCIA · Cuenta: $CUENTA"

sed -e "s/__INSTANCIA__/$INSTANCIA/g" -e "s/__CUENTA__/$CUENTA/g" \
  "$DIR/dashboard_unificado.json" > /tmp/dashboard_unificado.json

# Valida que el JSON sea correcto antes de enviarlo.
python3 -m json.tool /tmp/dashboard_unificado.json >/dev/null

aws cloudwatch put-dashboard --region $REGION --dashboard-name "$NOMBRE" \
  --dashboard-body file:///tmp/dashboard_unificado.json \
  --query 'DashboardValidationMessages' --output table

echo "Listo: https://$REGION.console.aws.amazon.com/cloudwatch/home?region=$REGION#dashboards/dashboard/$NOMBRE"
