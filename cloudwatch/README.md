# CloudWatch · logs centralizados, métricas personalizadas, alarmas y dashboard unificado

Orden de ejecución (AWS CloudShell, `us-east-1`; credenciales temporales del laboratorio, sin llaves):

```bash
bash 01_filtros_metricos.sh                       # 8 filtros → namespace AndysMotors
CORREO=usuario@duocuc.cl bash 02_alarmas_sns.sh   # 5 alarmas → SNS andysmotors-alertas
bash 03_dashboard_unificado.sh                    # AndysMotors-EFT-Incidente-Unificado
```

## `amazon-cloudwatch-agent.json`, explicado campo por campo

JSON no admite comentarios, así que el archivo se deja limpio para que el agente lo cargue y se documenta aquí.
Vive en la EC2 como `/opt/aws/amazon-cloudwatch-agent/etc/config.json` y se instaló en la EP3.

| Ruta en el JSON | Valor | Por qué |
|---|---|---|
| `agent.metrics_collection_interval` | `60` | Resolución estándar (60 s). La alta resolución cuesta 3 veces más en alarmas y no adelanta la detección de alarmas con período de 60 s. |
| `agent.run_as_user` | `root` | Necesario para leer `/var/log/andysmotors/*`, que escriben los contenedores. |
| `metrics.namespace` | `CWAgent` | Namespace estándar de las métricas del sistema operativo. |
| `metrics.append_dimensions.InstanceId` | `${aws:InstanceId}` | Una sola dimensión, de baja cardinalidad: identifica la EC2 en el dashboard. |
| `metrics.metrics_collected.mem.measurement` | `mem_used_percent` | La memoria es el recurso crítico con 11 contenedores en 4 GB. CloudWatch no la mide sin agente. |
| `metrics.metrics_collected.disk` | `used_percent` en `/` | La TSDB de Prometheus y los logs viven en el disco raíz. |
| `logs.logs_collected.files.collect_list[]` | 6 entradas | Una por plataforma: `web`, `stock`, `agenda`, `crm`, `pagos` y `gateway`. |
| `…collect_list[].file_path` | `/var/log/andysmotors/<plataforma>.log` | Directorio que el `docker-compose.yml` del caso monta desde el host (`LOG_DIR`). |
| `…collect_list[].log_group_name` | `/andysmotors/plataformas` | **Un** Log Group para las 6 plataformas: una sola consulta de Logs Insights y un solo filtro métrico cubren todo. |
| `…collect_list[].log_stream_name` | nombre de la plataforma | Un stream por plataforma: permite filtrar por origen sin parsear. |
| `…collect_list[].retention_in_days` | `7` | Retención explícita (en la EP4 un grupo sin expiración fue un hallazgo de costo). En producción: 30 días. |
| `logs.metrics_collected.prometheus.log_group_name` | `/andysmotors/prometheus` | Grupo donde el agente deja los eventos EMF. |
| `…prometheus.prometheus_config_path` | `…/etc/prometheus.yaml` | Targets `127.0.0.1:8081-8086` que el agente lee cada 1 min. |
| `…emf_processor.metric_namespace` | `AndysMotors/Negocio` | Namespace de las métricas de negocio publicadas desde `/metrics`. |
| `…metric_declaration[0]` | `agendamientos_(solicitados\|confirmados)_total` por `servicio` y `servicio+sucursal` | Base del widget «solicitadas vs. guardadas» del dashboard unificado. |
| `…metric_declaration[1]` | `oportunidades_(creadas\|vinculadas)_total`, `monto_transado_clp_total` | Negocio de CRM y Pagos. |
| `…metric_declaration[2]` | `pagos_total` por `servicio+resultado` | Pagos aprobados, rechazados y con error. |

## Por qué filtros métricos y no `PutMetricData`

El evento `"agendamiento descartado sin persistir"` ya existe en el log: es la evidencia más directa de la
falla. Un filtro métrico lo convierte en métrica **sin código nuevo, sin credenciales y sin otro proceso que
mantener**. El script de inyección de la EP4 sigue siendo válido para métricas que no aparecen en los logs.
