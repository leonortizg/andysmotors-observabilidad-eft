#!/bin/bash
# =============================================================================
# etiquetar_recursos_eft.sh - Taxonomia FinOps aplicada a TODOS los recursos
# de la solucion de observabilidad (AC-6) · Andys Motors EFT
# -----------------------------------------------------------------------------
# Ejecutar en AWS CloudShell (us-east-1). Continua la taxonomia de la EP4
# (4 claves obligatorias + 1 propia) y agrega los recursos nuevos de la EFT.
# Usa la Resource Groups Tagging API (la misma de Tag Editor; en Learner Lab la
# busqueda de Tag Editor esta bloqueada por una SCP).
#
# Taxonomia (valores de lista cerrada, claves en PascalCase sin tildes):
#   Entorno        Produccion | Staging | Desarrollo | Laboratorio
#   Responsable    equipo-sre | equipo-desarrollo | equipo-datos | finanzas
#   CentroDeCostos CC-TI-OBS-001 (observabilidad) | CC-TI-APP-002 (aplicaciones) | CC-COM-003
#   Proyecto       AndysMotors-Observabilidad | AndysMotors-Plataforma
#   Plataforma     web | crm | stock | agenda | pagos | transversal
#   Incidente      INC-2026-1114  (NUEVA en la EFT: atribuye el gasto del plan
#                  de mejora al incidente que lo origino, para medir su ROI)
# =============================================================================
set -u
REGION=us-east-1
CUENTA=$(aws sts get-caller-identity --query Account --output text)
INSTANCIA=${INSTANCIA:-$(aws ec2 describe-instances --region $REGION \
  --filters Name=tag:Name,Values=andys-motors Name=instance-state-name,Values=running,stopped \
  --query 'Reservations[0].Instances[0].InstanceId' --output text)}
VOLUMEN=$(aws ec2 describe-instances --region $REGION --instance-ids "$INSTANCIA" \
  --query 'Reservations[0].Instances[0].BlockDeviceMappings[0].Ebs.VolumeId' --output text)
SG=$(aws ec2 describe-instances --region $REGION --instance-ids "$INSTANCIA" \
  --query 'Reservations[0].Instances[0].SecurityGroups[0].GroupId' --output text)
echo "Instancia $INSTANCIA · Volumen $VOLUMEN · SG $SG"

etiquetar () {  # $1 = "K=V,K=V" ; resto = ARNs
  local tags=$1; shift
  local fallos
  fallos=$(aws resourcegroupstaggingapi tag-resources --region $REGION \
    --resource-arn-list "$@" --tags "$tags" --query 'FailedResourcesMap' --output json)
  echo "  -> $# recurso(s) · fallidos: $fallos"
}

OBS="Entorno=Laboratorio,Responsable=equipo-sre,CentroDeCostos=CC-TI-OBS-001,Proyecto=AndysMotors-Observabilidad,Incidente=INC-2026-1114"
APP="Entorno=Laboratorio,Responsable=equipo-desarrollo,CentroDeCostos=CC-TI-APP-002,Proyecto=AndysMotors-Plataforma,Incidente=INC-2026-1114"
ARN_AL=arn:aws:cloudwatch:$REGION:$CUENTA:alarm

echo "[1] Computo compartido: EC2 t3.medium (caso + Prometheus/Grafana), EBS y SG"
#     La EC2 aloja aplicaciones Y monitoreo: se imputa a aplicaciones y en el
#     informe se prorratea (3 de 11 contenedores = monitoreo).
etiquetar "$APP,Plataforma=transversal" \
  arn:aws:ec2:$REGION:$CUENTA:instance/$INSTANCIA \
  arn:aws:ec2:$REGION:$CUENTA:volume/$VOLUMEN \
  arn:aws:ec2:$REGION:$CUENTA:security-group/$SG

echo "[2] Logs centralizados y topico de soporte"
etiquetar "$OBS,Plataforma=transversal" \
  "arn:aws:logs:$REGION:$CUENTA:log-group:/andysmotors/plataformas" \
  "arn:aws:logs:$REGION:$CUENTA:log-group:/andysmotors/prometheus" \
  arn:aws:sns:$REGION:$CUENTA:andysmotors-alertas

echo "[3] Alarmas de negocio y tecnicas, por plataforma"
etiquetar "$OBS,Plataforma=agenda"      $ARN_AL:AndysMotors-Agenda-Silenciosa
etiquetar "$OBS,Plataforma=crm"         $ARN_AL:AndysMotors-CRM-Oportunidades-Sin-Cliente
etiquetar "$OBS,Plataforma=pagos"       $ARN_AL:AndysMotors-Pagos-Rechazos-Anomalos $ARN_AL:AndysMotors-Pagos-Latencia-p95
etiquetar "$OBS,Plataforma=transversal" $ARN_AL:AndysMotors-BD-Degradacion-Latencia

echo "[4] Control presupuestario FinOps de la EP4 (si sigue existiendo)"
etiquetar "Entorno=Laboratorio,Responsable=finanzas,CentroDeCostos=CC-TI-OBS-001,Proyecto=AndysMotors-Observabilidad,Plataforma=transversal" \
  $ARN_AL:AndysMotors-FinOps-Costo-PutMetricData \
  arn:aws:sns:$REGION:$CUENTA:andysmotors-finops-alertas

echo "[5] Retencion de logs (hallazgo de costo de la EP4: grupo sin expiracion)"
for G in /andysmotors/plataformas /andysmotors/prometheus; do
  aws logs put-retention-policy --region $REGION --log-group-name "$G" --retention-in-days 7 \
    && echo "  -> $G: retencion 7 dias"
done

echo "[6] Dashboards de CloudWatch: la API no admite etiquetas en dashboards."
echo "    Se gobiernan por convencion de nombre: AndysMotors-<Proposito>."
