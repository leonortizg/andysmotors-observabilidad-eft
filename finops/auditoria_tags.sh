#!/bin/bash
# =============================================================================
# auditoria_tags.sh - Verifica que cada recurso del caso cumpla la taxonomia
# (5 claves obligatorias con valores permitidos). Evidencia de AC-6.
# Ejecutar en AWS CloudShell despues de etiquetar_recursos_eft.sh.
# =============================================================================
set -u
aws resourcegroupstaggingapi get-resources --region us-east-1 \
  --resource-type-filters ec2:instance ec2:volume ec2:security-group logs sns cloudwatch \
  --output json > /tmp/recursos.json

python3 - <<'PY'
import json
PERMITIDOS = {
    "Entorno": {"Produccion", "Staging", "Desarrollo", "Laboratorio"},
    "Responsable": {"equipo-sre", "equipo-desarrollo", "equipo-datos", "finanzas"},
    "CentroDeCostos": {"CC-TI-OBS-001", "CC-TI-APP-002", "CC-COM-003"},
    "Proyecto": {"AndysMotors-Observabilidad", "AndysMotors-Plataforma"},
    "Plataforma": {"web", "crm", "stock", "agenda", "pagos", "transversal"},
}
recursos = json.load(open("/tmp/recursos.json"))["ResourceTagMappingList"]
ok = 0
print(f"{'ESTADO':10} {'RECURSO':62} DETALLE")
for r in sorted(recursos, key=lambda r: r["ResourceARN"]):
    arn = r["ResourceARN"]
    if "andys" not in arn.lower() and not any(t["Key"] == "Proyecto" for t in r.get("Tags", [])):
        continue  # recursos ajenos al caso (laboratorio) no se auditan
    tags = {t["Key"]: t["Value"] for t in r.get("Tags", [])}
    problemas = [f"falta {k}" for k in PERMITIDOS if k not in tags]
    problemas += [f"{k}={tags[k]} no permitido" for k in PERMITIDOS if k in tags and tags[k] not in PERMITIDOS[k]]
    ok += not problemas
    nombre = arn.split(":", 5)[-1][:62]
    print(f"{'CUMPLE' if not problemas else 'NO CUMPLE':10} {nombre:62} {', '.join(problemas) or tags.get('CentroDeCostos')}")
total = sum(1 for _ in recursos)
print(f"\nRecursos del caso que cumplen la taxonomia: {ok}")
PY
