# Paso a paso de implementación y captura de evidencias · EFT ADY1103

> Guía para ejecutar la solución en AWS Academy Learner Lab y tomar **todas** las evidencias que pide la pauta.
> Reutiliza la infraestructura de la EP3/EP4: EC2 `andys-motors`, Log Group `/andysmotors/plataformas`,
> tópico SNS `andysmotors-alertas` (suscripción confirmada) y la taxonomía de etiquetas.
>
> Tiempo estimado: **~2 h 30 min** (≈ 45 min de preparación, 62 min de simulación y 30 min de cierre).

## 0. Mapa pauta → evidencia

| # | Indicador de la pauta (peso) | Dónde se cumple | Evidencias |
|---|---|---|---|
| 1 | Integra los 3 tipos de monitoreo (3 %) | README §3 y §4 | — |
| 2 | Umbrales fundamentados en los SLA (3 %) | README §4.5 | — |
| 3 | Targets de Prometheus funcionando (5 %) | `prometheus.yml` | E02, E03 |
| 4 | ≥ 3 consultas PromQL con evidencia (3 %) | `promql/consultas.md` | Q1-Q4 |
| 5 | Archivos comentados (2 %) | `monitoring/`, `cloudwatch/README.md` | — |
| 6 | Dashboard unificado de CloudWatch (5 %) | `cloudwatch/03_…` | E12, G4 |
| 7 | Alarma + SNS (5 %) | `cloudwatch/02_…` | E07-E11 |
| 8 | Etiquetado (2 %) | `finops/etiquetar_…` | E13-E16 |
| 9 | Proyección financiera (2 %) | README §4.9 | E17 |
| 10-16 | Presentación (70 %) | Se apoya **solo** en estas evidencias | G1-G4, T1-T6, tabla de detección |

El indicador 14 (trazabilidad de la métrica personalizada) vale **18 %**: las capturas T1 a T6 son las más
importantes de toda la evaluación.

---

## 1. Preparar la cuenta (≈ 10 min)

1. **Start Lab** → abre la consola en **us-east-1**.
2. EC2 → Instancias: ubica `andys-motors`.
3. **Cambia el tipo a t3.medium** (los 11 contenedores no caben en 2 GB):
   1. *Instance state → Stop instance*. Espera a `Stopped`.
   2. *Actions → Instance settings → Change instance type* → `t3.medium` → *Apply*.
   3. *Instance state → Start instance*.
   4. 📸 **E01**: detalle de la instancia con *Instance type = t3.medium* y estado *Running*.
4. **Security Group** `andys-motors-sg` → *Edit inbound rules* → agrega:
   - Custom TCP `3000` (Grafana), origen **My IP**.
   - Custom TCP `9090` (Prometheus), origen **My IP**.
5. Anota la **nueva IP pública** (cambia al detener y encender la instancia).

## 2. Publicar el repositorio en GitHub (≈ 5 min, desde la iMac)

La carpeta `andysmotors-observabilidad-eft` ya contiene todo el código. En la Terminal de la iMac:

```bash
cd ~/Library/CloudStorage/OneDrive-FundacionInstitutoProfesionalDuocUC/MONITOREO_Y_OBSERVABILIDAD_001V_SEM4/EXAMEN/andysmotors-observabilidad-eft
git init -b main && git add . && git commit -m "EFT: solucion de observabilidad Andys Motors"
# Crea en github.com un repositorio PÚBLICO vacío llamado andysmotors-observabilidad-eft y luego:
git remote add origin https://github.com/<tu-usuario>/andysmotors-observabilidad-eft.git
git push -u origin main
```

Al final volverás a subir el repositorio con las evidencias (paso 8).

## 3. Levantar el stack en la EC2 (≈ 10 min)

EC2 → `andys-motors` → *Connect → EC2 Instance Connect*:

```bash
# 3.1 Verificar que el caso y el agente siguen operativos
cd ~/ADY1103-Activities && git pull                     # trae la carpeta eft/
docker ps --format 'table {{.Names}}\t{{.Status}}'      # 8 contenedores andys-*
sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a status   # "running"
df -h /                                                  # si el disco supera el 80 %, ver Anexo A

# 3.2 Clonar TU repositorio y configurar la clave de Grafana
cd ~ && git clone https://github.com/<tu-usuario>/andysmotors-observabilidad-eft.git
cd andysmotors-observabilidad-eft/monitoring
cp .env.example .env && nano .env                        # cambia GRAFANA_ADMIN_PASSWORD

# 3.3 Levantar y verificar
cd .. && bash scripts/instalar_stack.sh
```

El script debe terminar con **`9/9 targets UP`** y `23 reglas en 4 grupos`.

- 📸 **E02**: `http://<IP>:9090/targets` con los 4 jobs en verde (`andysmotors` 6/6, `haproxy`, `node`, `prometheus`).
- 📸 **E03**: `http://<IP>:9090/rules` mostrando los grupos `andys_sli_tecnicos`, `andys_sli_negocio`,
  `andys_perdidas_clp` y `andys_alertas`.
- Abre Grafana `http://<IP>:3000` (usuario `admin` y tu clave) → *Dashboards → AndysMotors · EFT*: deben
  aparecer los 3 dashboards con datos.

> Si un panel de Grafana sale con error o vacío, anota cuál y qué dice: lo ajustamos antes de simular.
> El panel «Costo real de API de CloudWatch» depende de que el rol LabRole permita leer CloudWatch desde
> Grafana. Si da *AccessDenied*, se puede quitar: el costo también se muestra en el dashboard unificado.

## 4. CloudWatch: filtros, alarmas, dashboard y etiquetas (≈ 10 min)

Abre **CloudShell** (icono `>_`) en us-east-1:

```bash
git clone https://github.com/<tu-usuario>/andysmotors-observabilidad-eft.git && cd andysmotors-observabilidad-eft

bash cloudwatch/01_filtros_metricos.sh
CORREO=leon.ortiz@duocuc.cl bash cloudwatch/02_alarmas_sns.sh
bash cloudwatch/03_dashboard_unificado.sh
bash finops/etiquetar_recursos_eft.sh
bash finops/auditoria_tags.sh
```

- Si `02_…` dice «Suscripción creada», **confírmala en el correo antes de seguir**.
- 📸 **E05**: CloudWatch → Log groups → `/andysmotors/plataformas` → pestaña *Metric filters* (8 filtros).
- 📸 **E07**: SNS → Topics → `andysmotors-alertas` → *Subscriptions*: correo en estado **Confirmed**.
- 📸 **E08**: CloudWatch → *All alarms*, filtrado por `AndysMotors-`: las 5 alarmas en `OK` o *Insufficient data*.
- 📸 **E13**: salida de `auditoria_tags.sh` en CloudShell (todas las filas `CUMPLE`).
- 📸 **E14 / E15 / E16**: pestaña *Tags* de la EC2, de la alarma `AndysMotors-Agenda-Silenciosa` y del Log Group.

## 5. Antes de simular: checklist (≈ 5 min)

- [ ] 9/9 targets UP en Prometheus.
- [ ] Los 3 dashboards de Grafana muestran datos. Rango **Last 1 hour**, refresco **10 s**.
- [ ] Suscripción SNS **Confirmed**.
- [ ] Dashboard `AndysMotors-EFT-Incidente-Unificado` abierto, rango **1 h**, refresco automático **10 s**.
- [ ] Prepara la grabación de pantalla de la iMac: **Cmd + Shift + 5 → Grabar parte de la pantalla**,
      ajustada a la ventana del navegador (o usa Kap, que exporta GIF directo).
- [ ] Ten abiertas 4 pestañas: Grafana Negocio, Grafana Infraestructura, Grafana Costos y el dashboard de CloudWatch.

> **Prueba opcional (31 min):** si quieres ensayar antes, ejecuta la simulación con `--velocidad 12`. Con esa
> velocidad algunas fallas duran poco y las alarmas de 2 de 3 minutos pueden no alcanzar a dispararse.

## 6. Simulación del incidente y grabación (62 min)

En la EC2 (*EC2 Instance Connect*). Se lanza con `nohup` para que **no se corte si se cae la sesión del navegador**:

```bash
cd ~/ADY1103-Activities/Casos/AndysMotors/eft
export ANDYS_ADMIN_TOKEN=andys-lab           # el mismo valor del .env del caso
python3 scripts/simular_incidente.py --plan   # revisa el plan
mkdir -p ~/evidencias_eft
nohup python3 scripts/simular_incidente.py --salida ~/evidencias_eft > ~/evidencias_eft/simulacion.out 2>&1 &
date                                          # 📝 ANOTA LA HORA DE INICIO
tail -f ~/evidencias_eft/simulacion.out       # Ctrl+C solo cierra el tail; la simulación sigue
```

### Guion de grabación y capturas (minuto desde el inicio)

| Minuto | Evento | Qué grabar o capturar |
|---|---|---|
| 0-10 | Operación normal | 📸 **E04**: Log group → *Log streams* (6 streams con actividad). Captura cada dashboard «en verde» como referencia |
| **10 → 17** | **12: `agenda_silenciosa` ON** | 🎥 **G2** Grafana **Negocio**: el indicador «¿Se guardan las visitas?» pasa de verde a **rojo** y las líneas se separan. 📸 **T1**: la línea `agenda_silenciosa ON` en `simulacion.out` con su hora |
| 13-18 | La alarma reacciona | 📸 **T2**: CloudWatch → Log group → stream `agenda` → un evento `"agendamiento descartado sin persistir"` expandido (con `ts` y `sucursal`). 📸 **T3**: *Metrics → AndysMotors → AgendamientosDescartados* (Sum, 1 min) subiendo. 📸 **E09**: alarma `AndysMotors-Agenda-Silenciosa` en **In alarm** con el gráfico sobre el umbral. 📸 **T4**: pestaña *History* de la alarma (transición `OK → ALARM` con hora). 📸 **E10**: **correo** «ALARM: AndysMotors-Agenda-Silenciosa» (que se vean la hora y el remitente) |
| **19 → 31** | **21: `db_lenta` ON · 27: `gateway_lento` ON** | 🎥 **G1** Grafana **Infraestructura**: p95 de stock/CRM sube, p95 del proveedor se dispara a rojo y la CPU no cambia |
| **31 → 38** | **32: `crm_huerfano` · 35: `gateway_rechazos`** | 🎥 Continúa G2 o graba un segundo clip de Negocio: «¿Los vendedores ven a sus clientes?» y «¿Se aprueban los pagos?» en rojo |
| **38 → 44** | Todas las fallas activas | 🎥 **G3** Grafana **Costos y Pérdidas**: pérdida acumulándose en rojo y donut. 📸 **E11**: `http://<IP>:9090/alerts` con las alertas en **FIRING**. 📸 **Q1-Q4**: en `http://<IP>:9090/graph` pega cada consulta de `promql/consultas.md` (pestaña *Graph*, rango 1 h) |
| 44-47 | | 📸 **E12**: dashboard unificado de CloudWatch completo con alarmas en rojo. 📸 **E06**: Logs Insights con la consulta de eventos críticos |
| **47 → 60** | **48-58: las fallas se apagan una a una** | 🎥 **G4** dashboard unificado de CloudWatch: las alarmas vuelven a `OK`. 📸 **T6**: correo «OK: AndysMotors-Agenda-Silenciosa» (después del minuto 58) |
| 62 | Fin | La bitácora queda en `~/evidencias_eft/bitacora_incidente_<fecha>.csv` |

Consejos para los GIF: entre 15 y 40 s cada uno, solo la ventana del navegador, sin datos personales. Si grabas
video `.mov`, puedes pasármelo y lo convierto a GIF optimizado (< 10 MB) para que GitHub lo muestre en el README.

## 7. Después de la simulación (≈ 15 min)

En la **EC2**:

```bash
cd ~/andysmotors-observabilidad-eft
cp ~/evidencias_eft/bitacora_incidente_*.csv evidencias/bitacora/
# Historial de alarmas (si el rol de la EC2 no tiene permiso, ejecútalo en CloudShell y copia el JSON)
aws cloudwatch describe-alarm-history --region us-east-1 --alarm-name-prefix AndysMotors- \
  --history-item-type StateUpdate --max-items 200 --output json > evidencias/bitacora/historial_alarmas.json
python3 scripts/medir_deteccion.py evidencias/bitacora/bitacora_incidente_*.csv \
  --historial evidencias/bitacora/historial_alarmas.json | tee evidencias/tiempos_deteccion.md
cat evidencias/bitacora/bitacora_incidente_*.csv      # copia el contenido al mismo archivo en la iMac
```

- Pega la tabla de `tiempos_deteccion.md` en el README §4.10 y completa el resumen ejecutivo.
- 📸 **E17**: CloudWatch → *All metrics* → *Usage → By AWS Resource* → `PutMetricData` CallCount (Sum, 5 min)
  + *Add math* `(m1/1000)*0.01`.
- 📸 **E09/T4** si no alcanzaste durante la simulación: el historial de la alarma conserva las transiciones.

## 8. Completar el informe y publicar (≈ 15 min)

1. Copia cada captura y GIF a `evidencias/capturas/` y `evidencias/gifs/` **con el nombre exacto** de la tabla
   del Anexo B (el README ya los enlaza).
2. Busca `COMPLETAR` en el README y rellena: tu nombre, hora de inicio, tabla de detección, horas de la
   trazabilidad (T1-T6) y latencia del pipeline.
3. Publica:
   ```bash
   git add . && git commit -m "Evidencias de la simulación del incidente" && git push
   ```
4. Abre el repositorio en una **ventana privada** del navegador para confirmar que es público y que se ven
   las imágenes y los GIF.

## 9. Limpieza (después de tener TODO subido)

```bash
cd ~/andysmotors-observabilidad-eft/monitoring && docker compose down
cd ~/ADY1103-Activities/Casos/AndysMotors/demo && ./scripts/escenario.sh apagar-todo && docker compose --profile todo down
```

Luego detén o termina la instancia. La defensa es **sin consola en vivo**, así que no necesitas el laboratorio
encendido para presentar.

---

## Anexo A · Ampliar el disco si supera el 80 %

EC2 → *Volumes* → volumen de la instancia → *Modify* → 20 GiB. Luego, en la EC2:

```bash
sudo growpart /dev/nvme0n1 1 && sudo xfs_growfs -d / && df -h /
```

## Anexo B · Lista de evidencias con nombre de archivo

| Archivo | Contenido | Paso |
|---|---|---|
| `capturas/E01_ec2_t3medium.png` | EC2 en t3.medium, Running | 1 |
| `capturas/E02_prometheus_targets_up.png` | Targets 9/9 UP | 3 |
| `capturas/E03_prometheus_reglas.png` | Reglas de grabación y alertas cargadas | 3 |
| `capturas/E04_log_group_streams.png` | 6 log streams en `/andysmotors/plataformas` | 6 |
| `capturas/E05_filtros_metricos.png` | 8 filtros métricos | 4 |
| `capturas/E06_logs_insights_eventos.png` | Logs Insights: eventos críticos durante la simulación | 6 |
| `capturas/E07_sns_suscripcion_confirmada.png` | Suscripción Confirmed | 4 |
| `capturas/E08_alarmas_configuradas.png` | Las 5 alarmas | 4 |
| `capturas/E09_alarma_agenda_in_alarm.png` | Alarma principal en In alarm | 6 |
| `capturas/E10_correo_sns_alarm.png` | Correo ALARM recibido | 6 |
| `capturas/E11_prometheus_alerts_firing.png` | Alertas de Prometheus en FIRING | 6 |
| `capturas/E12_cloudwatch_dashboard_unificado.png` | Dashboard unificado completo | 6 |
| `capturas/E13_auditoria_tags_cli.png` | Salida de `auditoria_tags.sh` | 4 |
| `capturas/E14_tags_ec2.png` · `E15_tags_alarma.png` · `E16_tags_log_group.png` | Pestaña Tags | 4 |
| `capturas/E17_costo_aws_usage.png` | Costo de PutMetricData con Metric Math | 7 |
| `capturas/Q1_promql_latencia_p95.png` … `Q4_promql_errores_5xx.png` | Consultas en Prometheus › Graph | 6 |
| `capturas/T1_bitacora_agenda_on.png` … `T4_alarma_historial.png`, `T6_alarma_ok_correo.png` | Trazabilidad paso a paso | 6 |
| `gifs/G1_dashboard_infraestructura.gif` | Grafana Infraestructura durante db_lenta/gateway_lento | 6 |
| `gifs/G2_dashboard_negocio.gif` | Grafana Negocio durante agenda_silenciosa | 6 |
| `gifs/G3_dashboard_costos_perdidas.gif` | Grafana Costos y Pérdidas | 6 |
| `gifs/G4_cloudwatch_dashboard_unificado.gif` | CloudWatch unificado con alarmas cambiando | 6 |
| `bitacora/bitacora_incidente_<fecha>.csv` y `historial_alarmas.json` | Bitácora y alarmas | 7 |
