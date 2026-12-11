# Andys Motors · Plan de mejora de observabilidad tras el incidente INC-2026-1114

**Informe técnico ejecutivo · Evaluación Final Transversal**
ADY1103 Monitoreo y Observabilidad · Duoc UC · Diciembre 2026

| | |
|---|---|
| **Rol** | Ingeniero de Observabilidad e Infraestructura |
| **Estudiante** | Leonardo Ortiz Galvez |
| **Docente** | Andrés Sánchez |
| **Entorno** | AWS Academy Learner Lab · `us-east-1` · EC2 `andys-motors` (t3.medium) |
| **Insumos** | [`POST-MORTEM.md`](https://github.com/asanchezo-duoc/ADY1103-Activities/blob/main/Casos/AndysMotors/eft/POST-MORTEM.md) y [`simular_incidente.py`](https://github.com/asanchezo-duoc/ADY1103-Activities/blob/main/Casos/AndysMotors/eft/scripts/simular_incidente.py) del repositorio del docente |

---

## Declaración de uso de Inteligencia Artificial

En este trabajo **sí se usaron herramientas de Inteligencia Artificial**.

- **Herramienta:** Claude (Anthropic), modelo Claude Opus 5.5, en modo agente, con acceso de lectura a las
  carpetas de la EP3 y la EP4 del estudiante.
- **Propósitos específicos:**
  1. Analizar las instrucciones y la pauta de la EFT, el post-mortem y el script de simulación, y proponer un
     plan que cubra cada indicador.
  2. Redactar los archivos de configuración comentados (`docker-compose.yml`, `prometheus.yml`, reglas de
     grabación y de alerta, aprovisionamiento de Grafana), los generadores de los dashboards y los scripts de
     AWS CLI (filtros métricos, alarmas, dashboard unificado, etiquetado y auditoría).
  3. Validar la configuración antes de usar el laboratorio: se ejecutó una simulación acelerada del incidente
     en un entorno local con las 6 plataformas del caso y Prometheus, lo que permitió calibrar dos umbrales
     (sección 4.5).
  4. Calcular la proyección financiera (`finops/proyeccion_financiera.py`) y redactar el borrador de este informe.
  5. **Capturar las evidencias durante la simulación.** Con la extensión Claude in Chrome, Claude operó pestañas
     del navegador del estudiante (Grafana, Prometheus y la consola de AWS ya abierta por él) para tomar las
     capturas y los cuadros con los que armó los GIF (ffmpeg). Después rehízo sus capturas en alta resolución
     sobre los datos ya guardados de la simulación, con rangos de tiempo fijos. También tapó en las imágenes el
     correo y el encabezado de la cuenta antes de publicarlas.
- **Supervisión humana:** el estudiante hizo la implementación en su cuenta de AWS Academy (cambio a t3.medium,
  Security Group, despliegue del stack, scripts de CloudWatch y etiquetado), lanzó la simulación del incidente,
  inició sesión en Grafana y capturó el correo de SNS. Revisó cada archivo, cada evidencia y cada cifra antes de
  publicarlos.
- **Prompts utilizados:**
  1. *«Necesito ayuda con la siguiente actividad, para ello te dejo el siguiente archivo con instrucciones y
     rúbrica las cuales debemos cumplir al 100 %, este requiere un informe técnico ".md" el cual se compartirá
     en un repositorio GitHub público al evaluador, este debe ir con capturas y videos o gifs en algunas
     secciones»* (junto con las indicaciones del docente sobre el repositorio, los entregables y las
     recomendaciones).
  2. *«Favor considerar que la infraestructura de las evaluaciones 3 y 4 siguen desplegadas, entendería que se
     podrían reutilizar según las instrucciones del docente. Si necesitas analizar dicha infraestructura puedes
     analizar como contexto las carpetas EXP3/EV3 y EXP4/EV4.»*
  3. *«Para la implementación ya está abierta la consola de AWS, pero esta vez necesitaré tomar las evidencias
     yo mismo.»*
  4. Consultas puntuales durante la implementación: errores de credenciales vencidas en CloudShell, paneles sin
     datos antes de generar tráfico y cómo reiniciar el laboratorio sin perder la configuración.
  5. *«Me complica grabar todo yo, ¿es posible que lo grabes tú? ¿Te hace falta alguna extensión para ello?»* y
     *«Confirmo lo de la declaración del uso de IA … favor proceder, en Chrome está abierta la conexión de la
     instancia y el portal de AWS.»*
  6. *«Hay una diferencia notoria en la calidad de las imágenes y GIF que capturaste, necesito que lo repares para
     que se vea con la misma calidad con la que tomé yo las evidencias.»* y *«¿Puedes analizar por última vez el
     README y ver si cumple con la rúbrica antes de hacer la presentación?»*

---

## Índice

- [Resumen ejecutivo](#resumen-ejecutivo)
- [1. Introducción](#1-introducción)
- [2. Planteamiento del problema](#2-planteamiento-del-problema)
- [3. Objetivos de la observabilidad](#3-objetivos-de-la-observabilidad)
- [4. Desarrollo de la solución](#4-desarrollo-de-la-solución)
  - [4.1 Arquitectura propuesta y justificación](#41-arquitectura-propuesta-y-justificación)
  - [4.2 Métricas de infraestructura: Prometheus y exporters](#42-métricas-de-infraestructura-prometheus-y-exporters)
  - [4.3 Consultas PromQL](#43-consultas-promql)
  - [4.4 Instrumentación y logs centralizados](#44-instrumentación-y-logs-centralizados)
  - [4.5 Umbrales de alerta fundamentados en los SLA](#45-umbrales-de-alerta-fundamentados-en-los-sla)
  - [4.6 Alarmas y notificaciones](#46-alarmas-y-notificaciones)
  - [4.7 Dashboards](#47-dashboards)
  - [4.8 Trazabilidad de la métrica personalizada](#48-trazabilidad-de-la-métrica-personalizada)
  - [4.9 Estrategia FinOps](#49-estrategia-finops)
  - [4.10 Evidencias dinámicas y tiempos de detección](#410-evidencias-dinámicas-y-tiempos-de-detección)
- [5. Conclusiones](#5-conclusiones)
- [Estructura del repositorio y cómo reproducir](#estructura-del-repositorio-y-cómo-reproducir)
- [Referencias](#referencias)

---

## Resumen ejecutivo

El sábado 14 de noviembre, durante su campaña comercial más importante del semestre, Andys Motors operó
**4 h 38 min con el negocio degradado y cero alertas**. Lo detectó un cliente en el mesón de la sucursal
Maipú, 3 h 08 min después de la primera falla. El impacto directo fue de **CLP 154,8 millones**.

La causa raíz no fue técnica: las señales existían (métricas de negocio en `/metrics` y logs JSON en cada
servidor), pero **nadie las recolectaba, graficaba ni alertaba**. La observabilidad se había diseñado desde la
infraestructura (CPU, `/health`) y no desde el resultado del negocio.

Este plan implementa las acciones correctivas AC-1 a AC-7 del post-mortem:

| Acción | Implementación | Resultado |
|---|---|---|
| AC-1 Dashboard de Infraestructura | Prometheus + node_exporter + Grafana, RED por plataforma | 12 paneles, umbrales SLO/SLA |
| AC-2 Dashboard de Negocio | Métricas de negocio de las 6 plataformas | 8 paneles en lenguaje ejecutivo |
| AC-3 Dashboard de Costos y Pérdidas | Pérdida en CLP en tiempo real vs. costo de observar | 8 paneles |
| AC-4 Logs centralizados + dashboard unificado | CloudWatch Agent → `/andysmotors/plataformas` → 8 filtros métricos | 12 widgets |
| AC-5 Alarma de negocio + SNS | 5 alarmas sobre métricas personalizadas → `andysmotors-alertas` → correo | Detección en minutos |
| AC-6 Etiquetado FinOps | Taxonomía EP4 + clave `Incidente` | Auditoría por CLI |
| AC-7 Proyección financiera | USD 211/mes; evita entre CLP 96 y 124 millones por incidente | Se paga en < 17 días |

**Resultado de la simulación (10-dic-2026):** la solución detectó y notificó por correo las **5 fallas en entre
20 segundos y 2 min 11 s**. La falla más cara, la agenda silenciosa, se detectó en **1 min 35 s**, frente a las
3 h 08 min del incidente real (sección 4.10).

---

## 1. Introducción

**Andys Motors** es una automotora chilena que comercializa vehículos nuevos y usados certificados en cinco
sucursales: Santiago Centro, Providencia, Maipú, Concepción y Viña del Mar. Pertenece al **rubro del retail
automotriz**, cuyo modelo de negocio es de **ticket alto y baja frecuencia**: cada venta promedia
CLP 14,8 millones con un margen bruto de 9 % (CLP 1,33 millones). Por eso cada oportunidad comercial perdida
pesa mucho más que en un retail de consumo masivo.

El cliente no compra en línea. Su recorrido digital termina en una **visita agendada**, y la venta la cierra
un ejecutivo en la sucursal:

```mermaid
flowchart LR
  C[Cliente] -->|catálogo, stock| W[Sitio web]
  W -->|agendar visita| A[Agenda]
  W -->|contacto| CRM[CRM]
  A -->|visita a la sucursal| V[Ejecutivo de ventas]
  V -->|oportunidad| CRM
  V -->|reserva o pie| P[Pagos]
  P -->|autorización| G[(Proveedor externo de pagos)]
  A & CRM & P --> DB[(Base de datos central)]
```

Las seis plataformas (web, stock, agenda, CRM, pagos y el proveedor externo simulado) corren en contenedores
Docker detrás de un balanceador HAProxy y comparten una base de datos PostgreSQL. Para el negocio, tres
eventos importan: **una visita agendada que efectivamente queda guardada**, **una oportunidad asignada a su
cliente** y **un pago aprobado**. Si cualquiera de los tres falla en silencio, la venta se pierde aunque los
servidores estén sanos.

Este informe da continuidad a las evaluaciones parciales: la EP1 definió los niveles de servicio, la EP2 el
stack Prometheus/Grafana, la EP3 los logs, filtros y alarmas en CloudWatch y la EP4 la taxonomía de
etiquetas y el análisis FinOps. **Todo eso se aprobó, pero no se había llevado a producción** cuando ocurrió
el incidente.

---

## 2. Planteamiento del problema

### 2.1 El incidente INC-2026-1114 «Sábado de agendas fantasma»

| Hora | Evento | Escenario simulado |
|---|---|---|
| 10:12 | Despliegue de Agenda 2.3.0: responde `201 Created` en ~30 ms **sin guardar** el agendamiento | `agenda_silenciosa` |
| 10:30 | Correo masivo de la campaña: el tráfico sube ~2,5 veces | tráfico |
| 11:05 | Reporte de Marketing sin índice en la base de datos **primaria**: +300 a 900 ms por consulta | `db_lenta` |
| 11:40 | El proveedor externo de pagos pasa de ~250 ms a 3-8 s por autorización | `gateway_lento` |
| 12:10 | Se desactiva la vinculación cliente-oportunidad del CRM para «aliviar» la BD | `crm_huerfano` |
| 12:30 | El antifraude del proveedor rechaza ~45 % de los pagos (normal 4 %) | `gateway_rechazos` |
| 12:45 | Las cajas reportan «pagos lentos». Ticket **P3**, no se escala | — |
| **13:20** | **Detección por un reclamo de la sucursal Maipú** (9 clientes sin agenda) | — |
| 13:35 | Se declara Nivel 1 | — |
| 13:50-14:50 | Se mitigan las cinco fallas, una tras otra | OFF |

| Indicador de respuesta | Valor |
|---|---|
| MTTD (desde la primera falla) | **3 h 08 min** |
| MTTA (reconocer y declarar Nivel 1) | 15 min |
| MTTR | **4 h 38 min** |
| Alertas automáticas disparadas | **0** |

### 2.2 Niveles de servicio afectados

El post-mortem fija los niveles de servicio corporativos (§2.3). Los contrasto con los de mi EP1:

| SLI | Definición | SLO corporativo (09-19 h) | SLA | Mi EP1 |
|---|---|---|---|---|
| Disponibilidad técnica | respuestas no-5xx / totales | ≥ 99,5 % | ≥ 99,0 % | 99,9 % mensual (presupuesto de error 43,2 min/mes) |
| Latencia | p95 por plataforma | ≤ 2 s | ≤ 3 s | p95 de pagos ≤ 2.000 ms |
| Éxito de negocio | agendamientos guardados / solicitados | ≥ 99 % | ≥ 98 % | — (no existía: **es la brecha que el incidente expuso**) |
| Detección | tiempo hasta la primera alerta | — | — | ≤ 5 min en horario comercial |

Mi EP1 era más exigente en disponibilidad, pero **no tenía ningún SLI de negocio**. Es el mismo punto ciego del
post-mortem. En este plan adopto los SLO/SLA corporativos para los umbrales y mantengo, de mi EP1, el objetivo
de **detección ≤ 5 minutos**.

**Cumplimiento durante el incidente (ventana 10:00-15:00):**

| SLI | SLO | Observado | Resultado |
|---|---|---|---|
| Disponibilidad técnica, todas las plataformas | ≥ 99,5 % | 98,6 % (Pagos: **85,9 %**) | ❌ Incumplido, también el SLA |
| Latencia p95, sitio web | ≤ 2 s | 1,9 s | ⚠️ Al límite |
| Latencia p95, Pagos | ≤ 2 s | **7,4 s** | ❌ Incumplido, también el SLA (3 s) |
| Éxito de negocio, Agenda | ≥ 99 % | **0 %** entre 10:12 y 14:50 | ❌ Incumplido, también el SLA |

El presupuesto de error mensual de los tres SLO **se consumió completo en un día** y se congelaron los despliegues
hasta fin de mes.

### 2.3 Impacto

| Plataforma | Síntoma | Volumen | Pérdida (CLP) |
|---|---|---|---:|
| Agenda | Agendamientos confirmados al cliente y no guardados | 486 (272 no recuperados) | 76.083.840 |
| CRM | Oportunidades sin cliente | 163 (65 sin recontacto) | 12.121.200 |
| Pagos | Pagos lentos, rechazados o con error | 229 de 412 (47 reservas abandonadas) | 53.213.400 |
| Operación | Sala de crisis, call center y compensaciones | 214 clientes recontactados | 13.425.000 |
| **Total** | | | **154.843.440** |

### 2.4 Por qué no se vio: análisis del comportamiento anómalo

El hallazgo central es que **cada falla tenía una señal, pero en una capa que nadie miraba**:

| Falla | Lo que se miraba (todo verde) | Señal que existía y no se recolectaba |
|---|---|---|
| `agenda_silenciosa` | `201`, ~30 ms, sin errores; CPU < 46 %; `/health` 200 | `agendamientos_confirmados_total` **plano** mientras `agendamientos_solicitados_total` subía; logs `"agendamiento descartado sin persistir"` |
| `db_lenta` | CPU de RDS 71 % (sin alarma) | p95 de stock, agenda y CRM ×100, **sin cruzar el SLO de 2 s** |
| `gateway_lento` | CPU sin cambios | `dependencia_request_duration_seconds{destino="gateway-externo"}` |
| `crm_huerfano` | Ninguna señal técnica | `oportunidades_vinculadas_total` se separa de `oportunidades_creadas_total`; logs `"oportunidad creada sin cliente asociado"` |
| `gateway_rechazos` | Respuestas `402`, que no son 5xx | `pagos_total{resultado="rechazado"}` de 4 % a ~45 % |

**Comportamiento reproducido con el script del docente.** Al simular el incidente comprobé el mismo patrón:
con `agenda_silenciosa` activa, el panel «Visitas agendadas» muestra cómo la línea de visitas guardadas cae a cero
mientras la de solicitudes y la de lo que «el sitio web cree que se agendó» siguen igual, y la latencia de Agenda
**baja** (no escribe en la BD). La simulación también reveló dos comportamientos que el post-mortem no
menciona y que condicionaron el diseño de los umbrales (sección 4.5):

1. `db_lenta` sube el p95 de stock y CRM de ~5 ms a ~0,9 s, **por debajo del SLO de 2 s**. Una alerta que
   solo mire el SLO nunca la detectaría.
2. El proveedor externo devuelve un **~1 % de errores 502 permanente**. Pagos hereda ese 1 % y opera cerca de
   99 % de disponibilidad: no puede cumplir el SLO de 99,5 % aunque no haya incidente.

**Causa raíz (5 porqués):** ausencia de observabilidad orientada al negocio. Las fallas técnicas eran
inevitables. **Que duraran casi cinco horas, no.**

---

## 3. Objetivos de la observabilidad

**Objetivo general.** Si el incidente INC-2026-1114 se repite, detectarlo **en minutos y no en horas**,
notificar automáticamente a soporte y mostrar a la gerencia **cuánto dinero se está perdiendo por minuto**,
con un costo de observabilidad justificado frente a esas pérdidas.

| # | Objetivo específico | Meta medible | Acción |
|---|---|---|---|
| O1 | Recolectar telemetría de infraestructura, aplicación y negocio en un solo lugar | 9/9 targets `UP` en Prometheus, logs de 6/6 plataformas en CloudWatch | AC-1, AC-4 |
| O2 | Detectar cada una de las 5 fallas con una alerta específica | MTTD ≤ 5 min (objetivo de detección de la EP1) frente a 188 min | AC-5 |
| O3 | Notificar a soporte sin intervención humana | Correo SNS por cada alarma en estado `ALARM` y al volver a `OK` | AC-5 |
| O4 | Traducir cada falla al lenguaje de su audiencia | 3 dashboards (técnico, comercial, financiero), ≥ 3 paneles y ≥ 2 tipos de visualización cada uno, umbrales SLO/SLA | AC-1, AC-2, AC-3 |
| O5 | Valorizar la pérdida en tiempo real | Pérdida en CLP con los parámetros del post-mortem §4.2 | AC-3 |
| O6 | Atribuir el costo de la observabilidad | 100 % de los recursos etiquetables con la taxonomía | AC-6 |
| O7 | Justificar la inversión | ROI y período de recupero frente a la pérdida real | AC-7 |

**Integración de los tres tipos de monitoreo.** Ninguno basta por separado; la solución los correlaciona:

| Tipo | Pregunta | Herramienta | Falla del 14-nov que detecta |
|---|---|---|---|
| **Infraestructura** | ¿Está sana la plataforma? | node_exporter, métricas RED, CloudWatch EC2 | `db_lenta`, `gateway_lento` (y descarta la CPU como causa) |
| **Aplicación y negocio** | ¿Está ocurriendo lo que el negocio espera? | Métricas de negocio, logs JSON, filtros métricos | `agenda_silenciosa`, `crm_huerfano`, `gateway_rechazos` |
| **Costos** | ¿Cuánto se pierde y cuánto cuesta evitarlo? | Reglas PromQL en CLP, AWS/Usage, etiquetas | Prioriza la respuesta por impacto económico |

La correlación es lo que acorta la respuesta: el panel técnico dice **qué** componente se degradó, el de negocio
dice **si eso afecta a clientes** y el de costos dice **cuánto urge**. El 14-nov el ticket de pagos estuvo una hora
como P3 porque nadie sabía que costaba más de CLP 300 mil por minuto.

---

## 4. Desarrollo de la solución

### 4.1 Arquitectura propuesta y justificación

```mermaid
flowchart TB
  subgraph EC2["EC2 andys-motors · t3.medium · LabInstanceProfile"]
    direction TB
    H[HAProxy :80 / :8404] --> APPS["web :8081 · stock :8082 · agenda :8083<br/>crm :8084 · pagos :8085 · gateway :8086"]
    APPS --> PG[(PostgreSQL)]
    APPS -- "/metrics (prom-client)" --> PROM[Prometheus :9090<br/>reglas + alertas<br/>retención 7 d / 2 GB]
    H -- /metrics --> PROM
    NE[node_exporter :9100] --> PROM
    PROM --> GRAF[Grafana :3000<br/>Infraestructura · Negocio · Costos]
    APPS -- "/var/log/andysmotors/*.log (JSON)" --> CWA[CloudWatch Agent]
  end
  CWA -- logs --> CWL["CloudWatch Logs<br/>/andysmotors/plataformas"]
  CWA -- "EMF (métricas de negocio)" --> CWM[CloudWatch Metrics<br/>AndysMotors/Negocio]
  CWL -- 8 filtros métricos --> CWN[Métricas personalizadas<br/>namespace AndysMotors]
  CWN --> AL[5 alarmas]
  AL --> SNS[SNS andysmotors-alertas] --> MAIL[Correo a soporte]
  CWN & CWM & CWL --> DASH[Dashboard unificado<br/>AndysMotors-EFT-Incidente-Unificado]
  AU[AWS/Usage] --> DASH
  AU -. datasource CloudWatch .-> GRAF
```

**Decisiones y justificación:**

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| **Reutilizar la EC2 `andys-motors` de la EP3/EP4 y cambiarla de t3.small a t3.medium** | Crear una instancia nueva | Mantiene el CloudWatch Agent, el Log Group, el tópico SNS (suscripción ya confirmada) y las etiquetas. Con 11 contenedores, t3.small (2 GB) se queda sin memoria durante la simulación; t3.medium tiene 4 GB. |
| **Prometheus + Grafana en la misma EC2** (lab) / **instancia dedicada** (producción) | Amazon Managed Prometheus/Grafana | AMP/AMG no están disponibles en Learner Lab. En producción, el monitoreo va en una instancia aparte para que una caída de la plataforma no apague también la observabilidad (costo incluido en la proyección, §4.9). |
| **`network_mode: host`** para el stack | Unir Prometheus a la red Docker `andys` o usar la IP privada | Los `/metrics` ya están publicados en el host. Con red de host, `localhost` es la EC2, node_exporter ve la red real y no hay IP que cambie. El acceso a 3000/9090 lo limita solo el Security Group, abierto solo a mi IP. |
| **Dos caminos de telemetría: Prometheus (pull) y CloudWatch (push)** | Solo uno | Prometheus da resolución de 15 s, PromQL y costo marginal cero para los dashboards. CloudWatch da logs centralizados, alarmas administradas, SNS y sobrevive si la EC2 cae. Las alarmas que notifican a soporte viven en CloudWatch, fuera de la instancia que vigilan. |
| **Alarmas sobre filtros métricos de logs** | Script de inyección `PutMetricData` (EP4) | El log `"agendamiento descartado sin persistir"` es la evidencia más directa de la falla. El filtro no requiere código nuevo ni credenciales y cuesta USD 0,30/mes por métrica. |
| **Retención: 7 d en Prometheus, 7 d en CloudWatch Logs (lab) / 30 d (producción)** | Sin expiración | La EP4 detectó un Log Group sin expiración (hallazgo de costo). 30 días cubren el SLO mensual y el post-mortem. |

**Cambio de tipo de instancia (evidencia):**

![Instancia t3.medium](evidencias/capturas/E01_ec2_t3medium.png)

### 4.2 Métricas de infraestructura: Prometheus y exporters

Archivos (todos comentados línea por línea):

| Archivo | Contenido |
|---|---|
| [`monitoring/docker-compose.yml`](monitoring/docker-compose.yml) | Prometheus v2.55.1, node_exporter v1.8.2 y Grafana 11.3.1, con versiones fijas, límites de memoria y **rotación de datos** (`retention.time=7d`, `retention.size=2GB`) |
| [`monitoring/prometheus/prometheus.yml`](monitoring/prometheus/prometheus.yml) | 4 jobs y 9 targets: `prometheus`, `node`, `andysmotors` (6 plataformas) y `haproxy` |
| [`monitoring/prometheus/rules/andysmotors.yml`](monitoring/prometheus/rules/andysmotors.yml) | 13 reglas de grabación (SLI y pérdida en CLP) y 10 reglas de alerta (umbrales SLO/SLA) |
| [`monitoring/grafana/provisioning/`](monitoring/grafana/provisioning/) | Datasources Prometheus y CloudWatch (rol de la instancia, sin llaves) y proveedor de dashboards |

Decisiones de configuración destacadas:

- **`scrape_interval: 15s`**: una falla se ve en el panel en menos de 1 minuto, sin cargar la t3.medium.
- **Etiqueta `servicio`**: la pone cada aplicación (`prom-client`). No la repito en `prometheus.yml` para no
  provocar el conflicto `exported_servicio`. Agrego la etiqueta `capa` (aplicación, proveedor externo,
  borde, infraestructura).
- **`metric_relabel_configs`**: descarto en la ingesta las series de `/metrics` y `/health` (tráfico de
  monitoreo que distorsiona el p95) y del exporter de HAProxy conservo solo las 5 familias que uso.
- **`sample_limit: 10000`**: protege contra una explosión de cardinalidad.

**Evidencia: 9/9 targets `UP`**

![Targets de Prometheus](evidencias/capturas/E02_prometheus_targets_up.png)

![Reglas cargadas](evidencias/capturas/E03_prometheus_reglas.png)

### 4.3 Consultas PromQL

El detalle de cada consulta, su optimización y su evidencia está en [`promql/consultas.md`](promql/consultas.md).
Resumen de las orientadas a **fallas de infraestructura**:

| # | Consulta (forma corta) | Falla que aísla | Optimización |
|---|---|---|---|
| Q1 | `histogram_quantile(0.95, sum by (servicio, le)(rate(http_request_duration_seconds_bucket[5m])))` | `db_lenta`, `gateway_lento` | Agrega buckets antes del cuantil; regla de grabación |
| Q2 | `count(andys:http_latencia_p95:5m{servicio=~"stock\|agenda\|crm\|pagos"} > 0.5) >= 2` | `db_lenta` (causa común) | Reutiliza la serie pregrabada de Q1 |
| Q3 | `histogram_quantile(0.95, sum by (servicio, destino, le)(rate(dependencia_request_duration_seconds_bucket[5m])))` | `gateway_lento` (proveedor) | Separa la latencia propia de la del tercero |
| Q4 | `(sum by (servicio)(rate(http_requests_total{status_code=~"5.."}[5m])) or … * 0) / sum by (servicio)(rate(http_requests_total[5m]))` | Disponibilidad | `or … * 0` evita paneles vacíos |
| Q5 | `100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))` y memoria | Saturación de la EC2 | Promedio de todos los núcleos |

**Evidencias de ejecución durante la simulación:**

| Q1 · p95 por plataforma con `db_lenta` y `gateway_lento` | Q3 · p95 del proveedor externo |
|---|---|
| ![Q1](evidencias/capturas/Q1_promql_latencia_p95.png) | ![Q3](evidencias/capturas/Q3_promql_latencia_dependencias.png) |
| **Q2 · Degradación transversal de la BD** | **Q4 · Errores 5xx por plataforma** |
| ![Q2](evidencias/capturas/Q2_promql_degradacion_bd.png) | ![Q4](evidencias/capturas/Q4_promql_errores_5xx.png) |

### 4.4 Instrumentación y logs centralizados

**Instrumentación del código.** Cada plataforma usa `prom-client` y expone en `/metrics` dos familias:

- **Técnicas (RED):** `http_requests_total`, `http_request_duration_seconds` (histograma con buckets de 5 ms a
  10 s) y `dependencia_request_duration_seconds` para las llamadas salientes.
- **De negocio:** `agendamientos_solicitados_total` vs. `agendamientos_confirmados_total` (por sucursal),
  `oportunidades_creadas_total` vs. `oportunidades_vinculadas_total`, `pagos_total{resultado}` y
  `monto_transado_clp_total`.

El código ya emitía estas métricas el 14-nov. Lo que faltaba era recolectarlas. No modifiqué el código de las
aplicaciones: la instrumentación de esta solución consiste en **recolectar, derivar y valorizar** esas
señales.

**Logs.** El CloudWatch Agent de la EP3 ([`cloudwatch/amazon-cloudwatch-agent.json`](cloudwatch/amazon-cloudwatch-agent.json))
lee los seis archivos JSON de `/var/log/andysmotors/` y los envía al Log Group `/andysmotors/plataformas`, con un
Log Stream por plataforma. También lee los `/metrics` y publica las métricas de negocio como **EMF** en
`AndysMotors/Negocio`.

**Inyección de métricas personalizadas de negocio.** [`cloudwatch/01_filtros_metricos.sh`](cloudwatch/01_filtros_metricos.sh)
crea 8 filtros métricos que convierten eventos de log en métricas del namespace `AndysMotors`:

| Filtro | Patrón | Métrica | Escenario |
|---|---|---|---|
| Agendamientos descartados | `{ $.mensaje = "agendamiento descartado sin persistir" }` | `AgendamientosDescartados` | `agenda_silenciosa` |
| … por sucursal | mismo patrón, dimensión `Sucursal=$.sucursal` | `AgendamientosDescartadosPorSucursal` | `agenda_silenciosa` |
| Oportunidades sin cliente | `{ $.mensaje = "oportunidad creada sin cliente asociado" }` | `OportunidadesSinCliente` | `crm_huerfano` |
| Pagos solicitados | `POST /api/pagos` atendido | `PagosSolicitados` | base del % |
| Pagos fallidos | ídem con `status` 402 o 502 | `PagosFallidos` | `gateway_rechazos` |
| Latencia de peticiones | `peticion atendida`, valor `$.duracion_ms`, dimensión `Servicio` | `LatenciaPeticionMs` (p95) | `db_lenta`, `gateway_lento` |
| Timeouts | `timeout llamando a una dependencia` | `TimeoutsDependencia` | contexto |
| Errores | `{ $.nivel = "error" }` | `ErroresAplicacion` | contexto |

Ninguna alarma usa el evento `"escenario de falla modificado"`: es una señal de administración del laboratorio
que no existiría en un incidente real.

![Logs de las 6 plataformas en CloudWatch](evidencias/capturas/E04_log_group_streams.png)

![Filtros métricos](evidencias/capturas/E05_filtros_metricos.png)

![Logs Insights: eventos críticos durante la simulación](evidencias/capturas/E06_logs_insights_eventos.png)

### 4.5 Umbrales de alerta fundamentados en los SLA

Criterios de diseño, propios del **retail automotriz de ticket alto**:

1. **Un evento de negocio perdido vale más que un mes de observabilidad.** Una visita no guardada vale
   CLP 279.720 de margen esperado y la plataforma de observabilidad cuesta ~CLP 200.000 al mes. Por eso, los
   eventos que **no existen en operación normal** (agendamiento descartado, oportunidad sin cliente) se
   alertan con **tolerancia cero**.
2. **Amarillo = SLO, rojo = SLA.** El amarillo avisa que se consume el presupuesto de error y el rojo que se
   incumple el compromiso con el negocio.
3. **Horario comercial.** Los SLO rigen de 09:00 a 19:00. Las alarmas tratan los datos faltantes como
   «no infractor», así que de noche, sin tráfico, no hay alertas falsas.
4. **Se calibra con datos.** Dos umbrales se ajustaron tras simular el incidente (filas marcadas con ⚙️).

| Señal | Umbral | Persistencia | Fundamento |
|---|---|---|---|
| Éxito de Agenda (guardados/solicitados) | **< 98 %** (rojo), < 99 % (amarillo) | 1 min | SLA y SLO de éxito de negocio. El 14-nov fue 0 %. |
| `AgendamientosDescartados` (CloudWatch) | **≥ 1** por minuto | 1 de 1 | El evento no existe en operación normal. Cada uno es un cliente que llegará a una sucursal que no lo espera (CLP 279.720). |
| `OportunidadesSinCliente` | **≥ 1** por minuto | 1 de 1 | Ídem: el vendedor deja de ver a su cliente (CLP 186.480). |
| % de pagos fallidos | **> 10 %** | 2 de 3 min | Lo normal es 4 % de rechazo + ~1 % de error del proveedor. 10 % es 2,5 veces lo normal: ya no es variación estadística. Con 45 % se dispara en 2 min. |
| p95 de Pagos | **> 2.000 ms** | 2 de 3 min | SLO de latencia (y p95 de pagos ≤ 2.000 ms de mi EP1). 2 de 3 evita alertar por un pago lento aislado. |
| p95 del proveedor externo | **> 2 s** | 1 min | Mide al tercero con datos propios: el 14-nov el problema se le atribuyó sin evidencia. |
| ⚙️ p95 de 2 o más plataformas con BD (Prometheus) / p95 de Stock (CloudWatch) | **> 500 ms** | 1 min / 2 de 3 | Con `db_lenta`, el p95 sube de ~5 ms a ~0,9 s **sin cruzar el SLO de 2 s**. Un primer umbral de 1 s no se disparó en la prueba. 500 ms = 100 veces la línea base = 25 % del presupuesto de latencia: alerta **antes** de romper el SLO. |
| ⚙️ Disponibilidad (no-5xx) | Alerta **< 99 %** (SLA) por 5 min; panel amarillo < 99,5 % | 5 min | El proveedor devuelve ~1 % de 502 siempre, así que Pagos opera en ~99 %. Alertar a 99,5 % sería ruido permanente y fatiga de alertas. **Recomendación:** reintento automático o un segundo proveedor. |
| CPU / memoria de la EC2 | > 85 % / > 90 % | 5 min | Capacidad: con 11 contenedores en 4 GB, la memoria es el recurso crítico. |

**Impacto de la detección en el presupuesto de error.** Con detección en ≤ 5 min y mitigación en ~30 min, un
incidente como este consume ~35 min, es decir el **81 %** del presupuesto mensual de mi EP1 (43,2 min), y no
el 100 % en un solo día como ocurrió.

### 4.6 Alarmas y notificaciones

[`cloudwatch/02_alarmas_sns.sh`](cloudwatch/02_alarmas_sns.sh) crea 5 alarmas ligadas a las métricas
personalizadas. Todas notifican al tópico **`andysmotors-alertas`**, cuya suscripción por correo está confirmada
desde la EP3, al pasar a `ALARM` **y** al volver a `OK`:

| Alarma | Métrica personalizada | Condición | Escenario |
|---|---|---|---|
| **`AndysMotors-Agenda-Silenciosa`** (principal, AC-5) | `AndysMotors/AgendamientosDescartados` | Sum ≥ 1 en 60 s, 1 de 1 | `agenda_silenciosa` |
| `AndysMotors-CRM-Oportunidades-Sin-Cliente` | `AndysMotors/OportunidadesSinCliente` | Sum ≥ 1 en 60 s, 1 de 1 | `crm_huerfano` |
| `AndysMotors-Pagos-Rechazos-Anomalos` | Metric Math `100 * PagosFallidos / PagosSolicitados` | > 10 %, 2 de 3 | `gateway_rechazos` |
| `AndysMotors-Pagos-Latencia-p95` | `LatenciaPeticionMs` p95, `Servicio=pagos` | > 2.000 ms, 2 de 3 | `gateway_lento` |
| `AndysMotors-BD-Degradacion-Latencia` | `LatenciaPeticionMs` p95, `Servicio=stock` | > 500 ms, 2 de 3 | `db_lenta` |

En Prometheus, las 10 reglas de alerta aparecen en la página *Alerts* (`PENDING` → `FIRING`) y en Grafana se ven
como marcas rojas verticales sobre todos los gráficos. No desplegué Alertmanager para no duplicar el canal de
notificación: el aviso a soporte lo entrega CloudWatch + SNS, que no depende de la EC2 vigilada.

**Evidencias:**

| Suscripción SNS confirmada | Alarmas configuradas |
|---|---|
| ![SNS](evidencias/capturas/E07_sns_suscripcion_confirmada.png) | ![Alarmas](evidencias/capturas/E08_alarmas_configuradas.png) |
| **Alarma principal: período en `ALARM` (franja roja, 15:23 → 16:10 UTC)** | **Correo recibido por soporte** |
| ![ALARM](evidencias/capturas/E09_alarma_agenda_in_alarm.png) | ![Correo](evidencias/capturas/E10_correo_sns_alarm.png) |
| **Correo `ALARM` de la alarma de BD (detalle)** | **Correo `OK` de cierre (pagos)** |
| ![Correo ALARM BD](evidencias/capturas/E10b_correo_alarm_bd_detalle.png) | ![Correo OK](evidencias/capturas/E10c_correo_ok_pagos.png) |

La bandeja de soporte (E10) muestra los **10 correos** del incidente: 5 `ALARM` (12:23 a 12:46) y 5 `OK` (13:01 a
13:10), en el mismo orden en que la bitácora activó y desactivó cada falla. El correo de E10b incluye todo lo que
soporte necesita para actuar sin abrir la consola: severidad y acción en la descripción
(«ALTA · Latencia p95 de Stock > 500 ms … Revisar consultas en la primaria»), los datapoints que cruzaron el
umbral (870 ms frente a 500 ms) y el enlace directo a la alarma.

![Prometheus: alertas en FIRING](evidencias/capturas/E11_prometheus_alerts_firing.png)

E11 consulta `ALERTS{alertstate="firing"}` en el instante 15:48 UTC (12:48 en Chile): ese minuto estaban
disparadas las alertas de las 5 fallas, más `LatenciaP95SobreSLA` de gateway y pagos. Abajo, la cantidad de
alertas activas a lo largo de la simulación.

### 4.7 Dashboards

Los tres dashboards de Grafana se generan como código ([`monitoring/grafana/generar_dashboards.py`](monitoring/grafana/generar_dashboards.py))
y Grafana los carga solos al arrancar ([`monitoring/grafana/dashboards/`](monitoring/grafana/dashboards/)).
Comparten las mismas reglas de diseño:

| Requisito | Infraestructura | Negocio | Costos y Pérdidas |
|---|---|---|---|
| Audiencia y lenguaje | Equipo técnico: p95, 5xx, req/s, targets | Gerencia comercial: «¿se guardan las visitas?» | Gerencia y finanzas: millones de CLP |
| Paneles | 12 | 8 | 8 |
| Tipos de visualización | gauge, bar gauge, time series, state timeline, stat | stat, time series (línea y barras apiladas), bar gauge | stat, time series apilado, donut, bar gauge, tabla |
| Unidades y ejes | s, %, req/s, bytes/s; eje Y con título | %, visitas/min, pagos/min, MM CLP | MM CLP, MM CLP/min, «veces» |
| Semaforización | p95: verde < 2 s, amarillo ≥ 2 s (SLO), rojo ≥ 3 s (SLA). Disponibilidad: verde ≥ 99,5 %, amarillo ≥ 99 %, rojo < 99 % | Éxito: verde ≥ 99 %, amarillo ≥ 98 %, rojo < 98 %. Pagos aprobados: verde ≥ 94 %, rojo < 90 % | Rojo cuando la pérdida supera el **costo mensual** de la observabilidad |
| Elocuencia | Panel de texto «cómo leer», descripción en cada panel, marcas de alertas | Títulos en forma de pregunta de negocio | Pérdida y costo en la misma pantalla |

#### Dashboard 1 · Infraestructura (equipo técnico)

![Dashboard de Infraestructura](evidencias/gifs/G1_dashboard_infraestructura.gif)

Durante `db_lenta` y `gateway_lento` el panel de p95 pasa a amarillo/rojo, la línea del proveedor externo se
separa del resto y la CPU **no cambia**: la infraestructura «sana» no explicaba el incidente.

#### Dashboard 2 · Negocio (gerencia comercial)

![Dashboard de Negocio](evidencias/gifs/G2_dashboard_negocio.gif)

![Dashboard de Negocio con CRM y pagos](evidencias/gifs/G2b_dashboard_negocio_crm_pagos.gif)

Es el panel que habría detectado el incidente a las 10:13: «¿Se guardan las visitas agendadas?» pasa de verde a
**rojo** en un minuto, la línea de visitas guardadas cae a cero mientras las solicitadas siguen subiendo y el bar
gauge muestra qué sucursales recibirán clientes sin reserva.

#### Dashboard 3 · Costos y Pérdidas (gerencia general y finanzas)

![Dashboard de Costos y Pérdidas](evidencias/gifs/G3_dashboard_costos_perdidas.gif)

Responde la pregunta que nadie pudo contestar el 14-nov: **«¿cuánto dinero estamos perdiendo por minuto?»**. La
pérdida se calcula con los parámetros del post-mortem (§4.2) y se compara en la misma pantalla con el costo de la
observabilidad en el mismo período: unos **4,6 pesos por minuto**, frente a millones de pesos por minuto de
pérdida mientras la agenda está silenciosa.

> **Cómo leer las cifras de la simulación.** El generador de tráfico produce un volumen de agendamientos y pagos
> distinto al del 14-nov, así que la pérdida en pesos de la simulación **no** es la del incidente real. El
> dashboard demuestra el **método** (eventos perdidos × valor esperado) y el **ritmo** al que crece la pérdida.
> La proyección financiera (§4.9) usa exclusivamente las cifras del post-mortem.

#### Dashboard unificado en CloudWatch (AC-4)

[`cloudwatch/dashboard_unificado.json`](cloudwatch/dashboard_unificado.json) (12 widgets, creado con
[`03_dashboard_unificado.sh`](cloudwatch/03_dashboard_unificado.sh)) centraliza: el semáforo de las 5
alarmas, los contadores de eventos perdidos, Agenda solicitados vs. guardados (EMF), el % de pagos fallidos
(Metric Math), el p95 por plataforma desde logs, las pérdidas por sucursal, 3 consultas de Logs Insights, la
infraestructura EC2 y el costo de la API (FinOps).

![Dashboard unificado de CloudWatch](evidencias/capturas/E12_cloudwatch_dashboard_unificado.png)

![Dashboard unificado reaccionando al incidente](evidencias/gifs/G4_cloudwatch_dashboard_unificado.gif)

### 4.8 Trazabilidad de la métrica personalizada

Recorrido completo de **un** agendamiento descartado, desde la línea de log hasta el correo de soporte:

```mermaid
sequenceDiagram
  autonumber
  participant Cli as Cliente
  participant Ag as Agenda (v2.3.0)
  participant Log as /var/log/andysmotors/agenda.log
  participant CWA as CloudWatch Agent
  participant CWL as Log Group /andysmotors/plataformas
  participant MF as Filtro Filtro-Agendamientos-Descartados
  participant M as Métrica AndysMotors/AgendamientosDescartados
  participant AL as Alarma AndysMotors-Agenda-Silenciosa
  participant SNS as SNS andysmotors-alertas
  participant Sop as Correo de soporte
  Cli->>Ag: POST /api/agendamientos
  Ag-->>Cli: 201 Created (no guarda nada)
  Ag->>Log: {"nivel":"warn","mensaje":"agendamiento descartado sin persistir","sucursal":"Maipu",...}
  CWA->>CWL: envío del evento (stream "agenda")
  CWL->>MF: el patrón coincide
  MF->>M: +1 (datapoint de 60 s)
  M->>AL: Sum ≥ 1 → OK a ALARM
  AL->>SNS: publica la notificación
  SNS->>Sop: «ALARM: AndysMotors-Agenda-Silenciosa»
```

| Paso | Hora (UTC · Chile) | Evidencia |
|---|---|---|
| ① `agenda_silenciosa ON` (bitácora de `simular_incidente.py`) | 15:22:07 · 12:22:07 | ![T1](evidencias/capturas/T1_bitacora_terminal.png) · [CSV](evidencias/bitacora/bitacora_incidente_20261210-151007.csv) |
| ② Primera línea de log `"agendamiento descartado sin persistir"` en el stream `agenda` (sucursal Concepción) | 15:22:11 · 12:22:11 | ![T2](evidencias/capturas/T2_log_evento_descartado.png) |
| ③ La métrica personalizada `AndysMotors/AgendamientosDescartados` pasa de 0 a ~29 por minuto | minuto 15:22 | ![T3](evidencias/capturas/T3_metrica_personalizada.png) |
| ④ La alarma pasa de `OK` a `In alarm` y ejecuta la acción SNS sobre `andysmotors-alertas` | 15:23:42 / 15:23:43 | ![T4](evidencias/capturas/T4_alarma_historial.png) |
| ⑤ Llega el correo «ALARM: AndysMotors-Agenda-Silenciosa» a soporte (bandeja: 12:23) | 15:23 · 12:23 | ![Correo](evidencias/capturas/E10_correo_sns_alarm.png) |
| ⑥ Rollback (`OFF` 16:08:27): la alarma vuelve a `OK` a las 16:10:42 y SNS envía el correo de cierre | 16:10:42 / 16:10:43 | ![T6](evidencias/capturas/T6_alarma_ok_historial.png) |

**Latencia del pipeline** (② → ⑤): **1 min 32 s** desde la primera línea de log hasta la notificación. La domina el
período de 60 s del filtro métrico, más el intervalo de envío del agente (~5 s) y la evaluación de la alarma.

### 4.9 Estrategia FinOps

#### Etiquetado (AC-6)

Mantengo la taxonomía de la EP4 (4 claves obligatorias y 1 propia) y agrego la clave **`Incidente`**, que atribuye
el gasto del plan de mejora al incidente que lo originó. Así se puede medir su retorno.

| Clave | Valores permitidos | Pregunta que responde |
|---|---|---|
| `Entorno` | `Produccion` · `Staging` · `Desarrollo` · `Laboratorio` | ¿En qué ambiente vive? |
| `Responsable` | `equipo-sre` · `equipo-desarrollo` · `equipo-datos` · `finanzas` | ¿Quién responde por el recurso y su gasto? |
| `CentroDeCostos` | `CC-TI-OBS-001` (observabilidad) · `CC-TI-APP-002` (aplicaciones) · `CC-COM-003` | ¿Qué área paga? |
| `Proyecto` | `AndysMotors-Observabilidad` · `AndysMotors-Plataforma` | ¿A qué iniciativa pertenece? |
| `Plataforma` | `web` · `crm` · `stock` · `agenda` · `pagos` · `transversal` | ¿Qué sistema de negocio soporta? |
| `Incidente` (nueva) | `INC-2026-1114` | ¿Qué incidente justificó este gasto? |

Recursos etiquetados con [`finops/etiquetar_recursos_eft.sh`](finops/etiquetar_recursos_eft.sh): EC2, volumen
EBS, Security Group, 2 Log Groups, tópico SNS y las 5 alarmas (cada una con su `Plataforma`). Los dashboards de
CloudWatch no admiten etiquetas: se gobiernan por la convención de nombre `AndysMotors-<Propósito>`. El mismo
script fija la **retención de 7 días** en ambos Log Groups (en la EP4 había un hallazgo de un grupo «sin
expiración»).

Salida de [`finops/auditoria_tags.sh`](finops/auditoria_tags.sh), ejecutado en la EC2 con el rol de la instancia
(08-dic-2026):

```text
ESTADO     RECURSO                                                        DETALLE
CUMPLE     alarm:AndysMotors-Agenda-Silenciosa                            CC-TI-OBS-001
CUMPLE     alarm:AndysMotors-BD-Degradacion-Latencia                      CC-TI-OBS-001
CUMPLE     alarm:AndysMotors-CRM-Oportunidades-Sin-Cliente                CC-TI-OBS-001
CUMPLE     alarm:AndysMotors-FinOps-Costo-PutMetricData                   CC-TI-OBS-001
CUMPLE     alarm:AndysMotors-Pagos-Latencia-p95                           CC-TI-OBS-001
CUMPLE     alarm:AndysMotors-Pagos-Rechazos-Anomalos                      CC-TI-OBS-001
CUMPLE     instance/i-0fc4faafb857bc73e                                   CC-TI-APP-002
CUMPLE     security-group/sg-0d9309ec77526238e                            CC-TI-APP-002
CUMPLE     volume/vol-0ce160b7d65563c15                                   CC-TI-APP-002
CUMPLE     log-group:/andysmotors/plataformas                             CC-TI-OBS-001
CUMPLE     log-group:/andysmotors/prometheus                              CC-TI-OBS-001
CUMPLE     andysmotors-alertas                                            CC-TI-OBS-001
CUMPLE     andysmotors-finops-alertas                                     CC-TI-OBS-001

Recursos del caso que cumplen la taxonomia: 13
```

![Auditoría de etiquetas por CLI](evidencias/capturas/E13_auditoria_tags_cli.png)

| EC2 | Alarma | Log Group |
|---|---|---|
| ![](evidencias/capturas/E14_tags_ec2.png) | ![](evidencias/capturas/E15_tags_alarma.png) | ![](evidencias/capturas/E16_tags_log_group.png) |

#### Proyección financiera (AC-7)

Calculada con [`finops/proyeccion_financiera.py`](finops/proyeccion_financiera.py) (reproducible). Uso precios de
lista de us-east-1 y la estimación B de AWS Pricing Calculator de la EP4.

**Costo de la observabilidad propuesta (producción):**

| Componente | USD/mes |
|---|---:|
| CloudWatch: métricas, logs (30 d), 3 dashboards, alarmas · estimación B de la EP4 | 170,75 |
| EC2 t3.medium dedicada a Prometheus + Grafana (0,0416 USD/h × 730 h) | 30,37 |
| EBS gp3 50 GB para la TSDB de Prometheus (0,08 USD/GB-mes) | 4,00 |
| Filtros métricos EFT: 8 métricas + 11 series con dimensión (0,30 USD c/u) | 5,70 |
| 5 alarmas estándar EFT (0,10 USD c/u) | 0,50 |
| Amazon SNS: notificaciones por correo (primeras 1.000/mes gratis) | 0,00 |
| **Total mensual** | **211,32** |

- Anual: USD 2.535,84 = **CLP 2.409.048** (1 USD = CLP 950)
- Implementación (una sola vez): 80 h × CLP 25.000 = CLP 2.000.000
- **Costo del año 1: CLP 4.409.048**

**Pérdida evitable.** La pérdida de cada falla es proporcional a los minutos que estuvo activa sin mitigar. Con la
solución, cada falla dura *detección (≤ 5 min) + reconocimiento (15 min, igual que el MTTA del post-mortem) +
mitigación*:

| Escenario | Exposición agenda / CRM / pagos (min) | Pérdida residual CLP | **Pérdida evitada CLP** | ROI año 1 | Recupero* |
|---|---|---:|---:|---:|---|
| Conservador (mitigación = lo que tardó el 14-nov tras declarar el Nivel 1) | 95 / 80 / 65 | 58.893.056 | **95.950.384** | 2.076 % | 16,8 días |
| Esperado (alerta específica + runbook) | 35 / 35 / 50 | 30.824.093 | **124.019.347** | 2.713 % | 13,0 días |

\* Suponiendo un solo incidente de este tipo al año.

| Falla | Minutos reales | Minutos con la solución (conservador) | Pérdida real CLP | Pérdida residual CLP |
|---|---:|---:|---:|---:|
| agenda | 278 | 95 | 76.083.840 | 25.999.873 |
| crm | 145 | 80 | 12.121.200 | 6.687.559 |
| pagos | 160 | 65 | 53.213.400 | 21.617.944 |

**Lectura para la gerencia:**

- Un minuto de `agenda_silenciosa` cuesta **CLP 273.683**. **9 minutos** de esa falla pagan un año completo de
  observabilidad.
- Basta evitar el **2,8 %** de la pérdida de **un** incidente para pagar el año 1.
- Incluso en el escenario conservador, cada peso invertido evita ~22 pesos de pérdida.

**Costo observado en el laboratorio.** La telemetría del laboratorio se monitorea con el método de la EP4
(`AWS/Usage` CallCount de `PutMetricData` × USD 0,01/1.000) en el dashboard unificado y en el de Costos de Grafana.

![Costo observado](evidencias/capturas/E17_costo_aws_usage.png)

**Alarma de costo.** El gasto de la API también tiene su alarma: `AndysMotors-FinOps-Costo-PutMetricData`
(creada en la EP4 y etiquetada con la taxonomía, ver la auditoría) se dispara si el costo supera USD 0,00015 cada
5 minutos (la línea roja de E17) y avisa por el tópico `andysmotors-finops-alertas`. Durante toda la simulación el
costo quedó bajo ese umbral. En producción se suma un presupuesto de AWS Budgets por el monto mensual proyectado
(USD 211), con avisos al 80 % y al 100 %, filtrado por `Proyecto = AndysMotors-Observabilidad`.

### 4.10 Evidencias dinámicas y tiempos de detección

Simulación completa del incidente con `simular_incidente.py` (velocidad x6, ~62 min), ejecutada el
**10-dic-2026 de 12:10:07 a 13:11:49 (hora de Chile; 15:10:07 UTC)**. Bitácora: [`evidencias/bitacora/bitacora_incidente_20261210-151007.csv`](evidencias/bitacora/bitacora_incidente_20261210-151007.csv) (las horas `ON` de la tabla salen de ella).

**Tiempo de detección de cada falla** (generado con [`scripts/medir_deteccion.py`](scripts/medir_deteccion.py)
a partir de la bitácora, la serie `ALERTS` de Prometheus y el historial de alarmas de CloudWatch):

| Falla (escenario) | ON (hora Chile) · hora del incidente | Alerta Prometheus/Grafana | Detección Prometheus | Alarma CloudWatch + SNS | Detección CloudWatch + correo | Sin detectar el 14-nov* | Vuelta a OK tras el OFF |
|---|---|---|---:|---|---:|---:|---:|
| `agenda_silenciosa` | 12:22:07 · [10:12] | `AgendaNoPersisteAgendamientos` | 1 min 23 s | `AndysMotors-Agenda-Silenciosa` | **1 min 35 s** | 188 min | 2 min 15 s |
| `db_lenta` | 12:30:57 · [11:05] | `DegradacionTransversalBD` | 1 min 48 s | `AndysMotors-BD-Degradacion-Latencia` | **2 min 11 s** | 135 min | 2 min 41 s |
| `gateway_lento` | 12:36:47 · [11:40] | `ProveedorPagosLento` | 1 min 43 s | `AndysMotors-Pagos-Latencia-p95` | **1 min 29 s** | 100 min | 2 min 19 s |
| `crm_huerfano` | 12:41:47 · [12:10] | `CRMOportunidadesSinCliente` | 1 min 28 s | `AndysMotors-CRM-Oportunidades-Sin-Cliente` | **0 min 20 s** | 70 min | 1 min 10 s |
| `gateway_rechazos` | 12:45:07 · [12:30] | `PagosFallidosSobreNormal` | 1 min 38 s | `AndysMotors-Pagos-Rechazos-Anomalos` | **1 min 44 s** | 50 min | 3 min 24 s |

- **Detección Prometheus:** primer punto con `ALERTS{alertstate="firing"}` (resolución de 15 s). Las alertas usan
  `for: 1m`, por lo que el **panel** de Grafana cambia de color alrededor de un minuto antes.
- **Detección CloudWatch:** transición `OK → In alarm` del historial de cada alarma. La acción SNS (el correo) se
  ejecutó en el mismo segundo o el siguiente en los 5 casos.
- **Media de detección con notificación:** **1 min 28 s**, dentro del objetivo de detección de ≤ 5 min de mi EP1.
- La alarma del CRM detecta en 20 s porque el evento ocurre en cada oportunidad nueva y el filtro métrico lo
  convierte en datapoint dentro del primer minuto.

\* Minutos desde que la falla se encendió hasta la detección por el reclamo de la sucursal Maipú (13:20), con 0
alertas automáticas. Los tiempos de la solución son minutos **reales** de reloj: las ventanas de las alertas
(`rate` de 2 y 5 min, períodos de 60 s) no dependen de la velocidad de la simulación, así que en un incidente real
la detección tardaría lo mismo.

**GIF y videos:**

| Evidencia | Archivo |
|---|---|
| Dashboard de Infraestructura antes, durante y después de `db_lenta` / `gateway_lento` (12:28 → 13:08) | [G1](evidencias/gifs/G1_dashboard_infraestructura.gif) |
| Dashboard de Negocio durante `agenda_silenciosa` (12:19 → 12:25) | [G2](evidencias/gifs/G2_dashboard_negocio.gif) |
| Dashboard de Negocio durante `crm_huerfano` y `gateway_rechazos` (12:39 → 12:48) | [G2b](evidencias/gifs/G2b_dashboard_negocio_crm_pagos.gif) |
| Dashboard de Costos y Pérdidas acumulando pérdida (12:15 → 13:15) | [G3](evidencias/gifs/G3_dashboard_costos_perdidas.gif) |
| Dashboard unificado de CloudWatch acumulando eventos perdidos de 12:20 a 13:20 | [G4](evidencias/gifs/G4_cloudwatch_dashboard_unificado.gif) |

Cada GIF recorre los datos guardados de la simulación: todos los cuadros muestran el mismo dashboard, con el fin del
rango de tiempo adelantado entre 1 y 10 minutos por cuadro. El rango visible aparece arriba a la derecha de cada
cuadro. Los cuadros se capturaron a la resolución nativa de la pantalla (1544 px de ancho).

---

## 5. Conclusiones

**1. La observabilidad tiene que nacer del negocio y no de la infraestructura.** El 14-nov todos los
indicadores técnicos estaban en verde mientras la empresa perdía CLP 154 millones. En la simulación, la falla
más cara (`agenda_silenciosa`) **no movió ninguna métrica técnica**: solo la comparación «solicitadas vs.
guardadas» la revela. La alerta `AgendaNoPersisteAgendamientos` y la alarma `AndysMotors-Agenda-Silenciosa`
la detectaron en **1 min 23 s** y **1 min 35 s** (con el correo a soporte), frente a las 3 h 08 min del incidente real.

**2. Los tres tipos de monitoreo se necesitan entre sí.** El monitoreo de infraestructura localizó `db_lenta` y
`gateway_lento` y descartó la CPU como causa. El de negocio detectó las fallas «silenciosas». El de costos
convirtió cada falla en pesos por minuto, que es el dato que habría escalado el ticket de pagos de P3 a crítico una
hora antes. Ninguno de los tres habría bastado solo.

**3. Los umbrales se calibran con datos, no se copian.** La simulación mostró que un umbral de SLO de latencia
(2 s) **nunca habría visto** la degradación de la base de datos y que un SLO de disponibilidad de 99,5 % generaría
alertas permanentes por el 1 % de errores del proveedor. Ajustar esos dos umbrales con evidencia evita los dos
fracasos clásicos del monitoreo: el silencio y la fatiga de alertas.

**4. La inversión se justifica sola.** La plataforma cuesta USD 211 al mes. Evita entre CLP 96 y 124 millones por
incidente de este tipo y se paga en menos de 17 días con un solo incidente al año. Nueve minutos de agenda
silenciosa cuestan más que un año de observabilidad.

**5. Detección temprana con el modelo propuesto.** Si la arquitectura hubiera estado en producción el 14-nov:
a las ~10:14 soporte habría recibido el correo de `AndysMotors-Agenda-Silenciosa` y la gerencia habría visto
la pérdida acumulándose en el dashboard de Costos. El rollback de Agenda, que se hizo a las 14:50, se podría
haber hecho antes de las 11:00, antes del correo masivo de la campaña de las 10:30 que multiplicó el tráfico.

**Pendientes y recomendaciones** (fuera del alcance técnico de esta evaluación): AC-8 (no desplegar en días de
campaña), AC-9 (reportes en una réplica de lectura), AC-10 (pruebas que verifiquen la persistencia en la BD), un
mecanismo de reintento o segundo proveedor de pagos para el 1 % de errores permanentes, y mover Prometheus y
Grafana a una instancia dedicada en producción.

---

## Estructura del repositorio y cómo reproducir

```
.
├── README.md                          ← este informe
├── monitoring/                        ← stack Open Source (AC-1, AC-2, AC-3)
│   ├── docker-compose.yml             Prometheus + node_exporter + Grafana (comentado)
│   ├── .env.example                   clave de Grafana (el .env real no se versiona)
│   ├── prometheus/prometheus.yml      targets y relabeling (comentado)
│   ├── prometheus/rules/andysmotors.yml  reglas de grabación y alertas SLO/SLA
│   └── grafana/                       datasources, proveedor y 3 dashboards (+ generador)
├── promql/consultas.md                consultas PromQL con explicación y evidencia
├── cloudwatch/                        (AC-4, AC-5)
│   ├── amazon-cloudwatch-agent.json   agente: logs de las 6 plataformas + EMF
│   ├── 01_filtros_metricos.sh         8 filtros métricos → namespace AndysMotors
│   ├── 02_alarmas_sns.sh              5 alarmas → SNS andysmotors-alertas
│   ├── 03_dashboard_unificado.sh      crea el dashboard unificado
│   └── dashboard_unificado.json       cuerpo del dashboard (+ generador)
├── finops/                            (AC-6, AC-7)
│   ├── etiquetar_recursos_eft.sh      taxonomía de etiquetas + retención de logs
│   ├── auditoria_tags.sh              auditoría de cumplimiento por CLI
│   └── proyeccion_financiera.py       costo vs. pérdida evitable
├── scripts/
│   ├── instalar_stack.sh              levanta y verifica el stack en la EC2
│   └── medir_deteccion.py             tiempos de detección desde la bitácora
└── evidencias/                        capturas, GIF y bitácora de la simulación
```

Para reproducir: ver la guía paso a paso [`PASO_A_PASO_EFT.md`](PASO_A_PASO_EFT.md).

---

## Referencias

- Amazon Web Services. (2026). *Amazon CloudWatch pricing*. https://aws.amazon.com/cloudwatch/pricing/
- Amazon Web Services. (2026). *Creating metrics from log events using filters*. Amazon CloudWatch Logs User Guide. https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/MonitoringLogData.html
- Amazon Web Services. (2026). *Using metric math*. Amazon CloudWatch User Guide. https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/using-metric-math.html
- Beyer, B., Jones, C., Petoff, J., & Murphy, N. R. (2016). *Site Reliability Engineering: How Google runs production systems*. O'Reilly Media. https://sre.google/sre-book/table-of-contents/
- FinOps Foundation. (2026). *FinOps Framework*. https://www.finops.org/framework/
- Grafana Labs. (2026). *Configure thresholds*. Grafana documentation. https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/
- Prometheus Authors. (2026). *Recording rules*. Prometheus documentation. https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- Prometheus Authors. (2026). *Histograms and summaries*. Prometheus documentation. https://prometheus.io/docs/practices/histograms/
- Sánchez, A. (2026). *ADY1103-Activities: Caso Andys Motors, EFT* [Repositorio]. GitHub. https://github.com/asanchezo-duoc/ADY1103-Activities/tree/main/Casos/AndysMotors/eft
