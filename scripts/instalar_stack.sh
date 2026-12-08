#!/bin/bash
# =============================================================================
# instalar_stack.sh - Levanta Prometheus + node_exporter + Grafana en la EC2
# del caso y verifica que todos los targets queden UP.
# -----------------------------------------------------------------------------
# Ejecutar en la EC2 andys-motors (EC2 Instance Connect), como ec2-user,
# desde la raiz de este repositorio:
#
#   cd ~/andysmotors-observabilidad-eft && bash scripts/instalar_stack.sh
# =============================================================================
set -euo pipefail
RAIZ=$(cd "$(dirname "$0")/.." && pwd)

echo "== 1. Verificaciones previas =="
TIPO=$(TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60'); \
       curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-type)
echo "Tipo de instancia: $TIPO"
[ "$TIPO" = "t3.medium" ] || echo "AVISO: se recomienda t3.medium (4 GB). Con t3.small la simulacion se queda sin memoria."
free -h | head -2
docker compose version

echo "== 2. Entorno del caso actualizado y arriba =="
CASO=~/ADY1103-Activities/Casos/AndysMotors
( cd ~/ADY1103-Activities && git pull --ff-only )
( cd $CASO/demo && docker compose --profile todo up -d )
for p in 8081 8082 8083 8084 8085 8086; do
  printf "  :%s /health -> " $p; curl -s -o /dev/null -w "%{http_code}\n" localhost:$p/health
done
printf "  :8404 /metrics (HAProxy) -> "; curl -s -o /dev/null -w "%{http_code}\n" localhost:8404/metrics

echo "== 3. Stack de observabilidad =="
cd "$RAIZ/monitoring"
[ -f .env ] || { cp .env.example .env; echo "Se creo monitoring/.env: CAMBIA la clave de Grafana y vuelve a ejecutar."; exit 1; }
docker compose up -d
echo "Esperando 30 s a que Prometheus haga sus primeras lecturas..."
sleep 30

echo "== 4. Targets de Prometheus =="
curl -s localhost:9090/api/v1/targets | python3 -c '
import json, sys
t = json.load(sys.stdin)["data"]["activeTargets"]
for x in sorted(t, key=lambda x: x["labels"]["job"]):
    print(f"  {x[\"health\"].upper():5} {x[\"labels\"][\"job\"]:12} {x[\"scrapeUrl\"]}  {x[\"lastError\"]}")
print(f"  {sum(x[\"health\"]==\"up\" for x in t)}/{len(t)} targets UP")'

echo "== 5. Reglas cargadas =="
curl -s localhost:9090/api/v1/rules | python3 -c 'import json,sys; g=json.load(sys.stdin)["data"]["groups"]; print("  ", sum(len(x["rules"]) for x in g), "reglas en", len(g), "grupos")'

IP=$(TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60'); \
     curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
echo
echo "Prometheus: http://$IP:9090/targets   Grafana: http://$IP:3000  (solo desde tu IP, segun el Security Group)"
