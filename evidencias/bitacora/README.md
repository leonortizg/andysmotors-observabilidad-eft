# Bitácora de la simulación (10-dic-2026)

`bitacora_incidente_20261210-151007.csv` es la bitácora que genera `scripts/simular_incidente.py` del docente
(ejecución en la EC2 `andys-motors`, `--velocidad 6`). La EC2 usa la zona horaria UTC, por eso la columna
`hora_real_local` coincide con `hora_real_utc`; en hora de Chile (UTC−3) la simulación corrió de 12:10:07 a 13:11:47.

`hora_incidente` es la hora equivalente del incidente real del 14-nov (09:00–15:10), comprimida 6 veces.

![Bitácora en la terminal de la EC2](../capturas/T1_bitacora_terminal.png)

Los tiempos de detección de la sección 4.10 del README se miden desde cada fila `escenario … ON` de este archivo
hasta la primera alerta `FIRING` en Prometheus y el primer cambio a `ALARM` en CloudWatch. Los correos de SNS
(E10, E10b, E10c) confirman la hora de cada notificación; por ejemplo, la alarma de BD envió su correo a las
15:33:08 UTC, 2 min 11 s después de `db_lenta ON` (15:30:57).
