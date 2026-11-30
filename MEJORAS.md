# AforoSense · Mejoras realizadas

Cambios respecto a la versión compartida el 09/11/2026 (`Aforo_Dashboard` con puertos 3000/3443, sin login).

## 1. Detección y firmware del Nano

**Calibración automática (15/11)**
- Problema: con el umbral fijo, el sensor de salida veía el marco de enfrente a ~58 cm y quedaba siempre "ocupado"; el de entrada estaba al límite (~65 cm). Además el Nano tenía cargado un sketch antiguo.
- Al encender (o al pulsar **Conectar**, que reinicia el Nano), cada sensor mide su fondo vacío durante ~2 s. Umbral = fondo − margen, entre 20 y 70 cm.
- Recalibra solo si algo queda fijo delante más de 10 s o si el sensor ve más lejos que su fondo durante 3 s.
- Cada línea serie incluye ahora el umbral de cada sensor: `personas,entradas,salidas,distIn,distOut,umbralIn,umbralOut`, más una línea `calibracion,...` visible en la terminal de la página.
- Tope del umbral bajado de 100 a 70 cm: en la puerta real (~75 cm) un eco alternado a 75 cm contaba salidas falsas.

**Menos conteos falsos (15/11)**
- Una persona cuenta solo tras varias detecciones; el paso se libera tras 3 lecturas libres seguidas (una lectura suelta ya no suma otra vez).
- Se ignoran lecturas menores a 8 cm (rebotes del HC-SR04).
- Los dos sensores se disparan por turnos para que uno no reciba el eco del otro.

**Más sensibilidad (19/11)**
- ~12 lecturas por segundo (antes ~8): pausa entre sensores 60 → 30 ms y alcance máximo 4 m → 2,5 m.
- Cuenta con 2 detecciones de las últimas 3 lecturas: un eco perdido en medio del paso ya no anula la detección.
- Margen sobre el fondo 15 → 10 cm: detecta a quien pasa más cerca del lado opuesto del marco.
- Ajuste si aparecen entradas falsas: `MARGEN_CM` a 15 o `DETECT_N`/`VENTANA_N` a 2/2.

## 2. Panel web (dashboard)

**Conteos correctos de entradas y salidas (19/11)**
- Los celulares recibían los contadores crudos del Nano como si fueran "de hoy". Ahora la laptop envía las entradas y salidas del día.
- Entradas/salidas de hoy = suma de lo registrado por hora. El aforo lo lleva la página y se guarda: al pulsar Conectar (que reinicia el Nano) el día ya no vuelve a 0 con gente dentro.
- Los celulares anotan en su tabla los movimientos que llegan de la laptop.

**Pantalla congelada "Conectado pero sin señal" (16/11)**
- La página llamaba a `checkDayRollover()`, que no existía: cada línea del Nano daba `ReferenceError` y la pantalla nunca se actualizaba.
- Ahora la función existe: a medianoche guarda el día anterior y empieza el nuevo en cero.

**Desconexión del sensor (15/11)**
- La laptop detecta cuando se desconecta el USB (fin de lectura, evento `disconnect`, o 5 s sin datos) y avisa a los celulares.
- El servidor marca el sensor como desconectado si la laptop deja de sincronizar durante 8 s.
- Los celulares muestran "Sensor desconectado · último dato HH:MM" o "Sin conexión con la laptop".

**Reportes (15/11)**
- Las salidas por hora llegan a los celulares y su reporte diario se actualiza.
- La semana se reconstruye con los registros diarios reales (lunes a domingo); se eliminaron los valores de ejemplo que traía.
- La página muestra "Detectando" usando el umbral real de cada sensor.

## 3. Acceso y seguridad (15/11)
- Login validado en el servidor (`/api/login`), ya no en la página. Cuentas en `acceso.json` con hash scrypt.
- Token firmado de sesión que vence a las 12 h; si vence o cambia la clave, la página vuelve al login con un aviso.
- 5 intentos fallidos → la IP queda bloqueada 1 minuto.
- `/api/stream` exige token. `/api/sync` exige token y que la petición venga de la propia laptop: un celular del Wi-Fi no puede enviar conteos. Solo se aceptan campos conocidos, con límite de tamaño.
- Se quitó el CORS abierto (`*`): otra web abierta en la laptop no puede usar la API.
- El servidor solo sirve los archivos públicos de la app (nunca `acceso.json`, `key.pem`, `cert.pem` ni `server.js`).
- Clave cambiable por comando: `node server.js --clave <correo> <nueva_clave>`.
- Puertos cambiados a 3001 (HTTP) y 3444 (HTTPS) para no chocar con otros proyectos en 3000/3443.

## 4. Carcasa imprimible (nueva)
- Reemplaza el prototipo de cartón. Diseño paramétrico en Blender (`Carcasa_3D/generar_carcasa.py`), con proyectos 3MF listos para la FlashForge AD5X (perfil de 0,2 mm, 5 perímetros, sin soportes).
- Bloques de sensor 100 × 40 × 50 mm; bloque central 100 × 66 × 50 mm (más alto que el original para el shield real de ~52 × 59 mm).
- El shield va vertical en rieles con el USB-C y el jack DC saliendo por la base: soluciona el choque del USB con el chasis que tenía el prototipo.
- Tapas con labio y 2 tornillos M3; cuellos con collar de tope (separación fija de 20 mm) y paso para 4 cables Dupont por sensor.
- Piezas de prueba (15 y 32 min) para comprobar el diámetro de los transductores y el encaje del shield antes de imprimir el kit completo (5 h, 207 g).
- Detalle de piezas, perfil y medidas en `Carcasa_3D/LEEME.md`.

## 5. Documentación
- `Dashboard/EXPLICACION_CODIGO_PAGINA.txt` actualizado (puertos, `/api/stream`, ExcelJS, login, aviso de desconexión).
- `LEEME.md` con requisitos, puesta en marcha y credenciales; scripts `iniciar_windows.bat` e `iniciar_linux_mac.sh` para arrancar con doble clic.

## Pendiente de validar en la puerta
- Probar el firmware del 19/11 en la puerta real y ajustar `MARGEN_CM` si hay entradas falsas.
- Montaje recomendado: cada sensor en un marco distinto. Con los dos sensores en el mismo marco, una persona cuenta como entrada y salida a la vez (el firmware cuenta cada sensor por separado).
