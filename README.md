# AforoSense

Sistema inteligente de control y monitoreo de aforo de personas en tiempo real, diseñado para pequeños comercios y bodegas. Combina detección física mediante **Arduino Nano** y sensores ultrasónicos **HC-SR04**, un **panel web central** en la computadora de caja y sincronización en vivo hacia **celulares** conectados a la misma red Wi-Fi.

---

## Cómo funciona la aplicación

1. **Detección física (Arduino Nano):** Dos sensores ultrasónicos HC-SR04 se instalan en los puntos de acceso (**Puerta 1 = Entrada**, **Puerta 2 = Salida**). Al encenderse, el sistema realiza una calibración automática (~2 s) para medir la distancia del marco vacío y calcular el umbral de detección. Para evitar falsos conteos, los sensores se disparan de forma alternada y aplican un filtro de ventana (2 de las últimas 3 lecturas dentro del umbral).
2. **Lectura por USB (Web Serial API):** El Arduino envía por puerto serie (`9600` baudios) cada lectura en formato CSV (`personas,entradas,salidas,distIn,distOut,umbralIn,umbralOut`). Desde **Google Chrome o Microsoft Edge** en la laptop, el panel (`Dashboard/index.html`) recibe estos datos en tiempo real sin necesidad de drivers externos.
3. **Alertas y supervisión en PC:** Cuando la ocupación alcanza el **80 %** (aviso preventivo) o el **100 %** (alerta crítica), el panel web muestra un banner de alerta y reproduce una alarma acústica continua generada con **Web Audio API**, la cual persiste hasta que el operador la cierra manualmente (`✕` o tecla `X`).
4. **Sincronización en vivo hacia celulares (Node.js + SSE):** La laptop envía cada actualización mediante `POST /api/sync` al servidor local (`Dashboard/server.js`), el cual retransmite los datos al instante a todos los dispositivos móviles conectados mediante **Server-Sent Events (`/api/stream`)**.
5. **Notificaciones en el celular (PWA + HTTPS):** Al acceder desde el celular por el puerto seguro **HTTPS (`3444`)**, el **Service Worker (`Dashboard/sw.js`)** permite enviar alertas nativas directamente al centro de notificaciones y barra de estado del teléfono, acompañadas de vibración háptica.

---

## Diagrama de arquitectura y flujo de datos

```mermaid
flowchart LR
    subgraph Hardware ["Hardware (Puerta de Acceso)"]
        S1["Sensor HC-SR04<br/>Puerta 1 (Entrada)"]
        S2["Sensor HC-SR04<br/>Puerta 2 (Salida)"]
        ARD["Arduino Nano<br/>Calibración + Filtro 2/3"]
        S1 --> ARD
        S2 --> ARD
    end

    subgraph Laptop ["PC / Laptop de Caja"]
        WEB["Panel Web (index.html)<br/>Chrome / Edge · Web Serial API"]
        AUDIO["Alarma Sonora<br/>Web Audio API"]
        WEB --> AUDIO
    end

    subgraph Servidor ["Servidor Local (Node.js)"]
        SRV["server.js<br/>HTTP :3001 · HTTPS :3444<br/>Auth scrypt + Tokens"]
    end

    subgraph Movil ["Celulares (Mismo Wi-Fi)"]
        PWA["App Móvil PWA<br/>EventSource (/api/stream)"]
        SW["Service Worker (sw.js)<br/>Centro de Notificaciones"]
        PWA --> SW
    end

    ARD -- "USB Serial (9600 baudios)" --> WEB
    WEB -- "POST /api/sync (Token)" --> SRV
    SRV -- "SSE /api/stream" --> PWA
```

---

## Tecnologías utilizadas

| Capa | Tecnologías y herramientas |
| :--- | :--- |
| **Hardware y Firmware** | Arduino Nano (ATmega328P), 2× sensores ultrasónicos HC-SR04, Shield de expansión, C++ (Arduino IDE), comunicación serie USB. |
| **Backend** | Node.js 18+ (sin dependencias externas de `npm`), módulos nativos (`http`, `https`, `fs`, `os`, `crypto`), Server-Sent Events (SSE), autenticación con hash `scrypt` y tokens firmados (12 h), TLS/HTTPS local (`cert.pem` / `key.pem`). |
| **Frontend y PWA** | HTML5, CSS3, JavaScript, Web Serial API, Web Audio API, Service Worker, Web Notifications API, Chart.js, ExcelJS, QRCode.js. |
| **Diseño 3D y Carcasa** | Python paramétrico para Blender (`Carcasa_3D/generar_carcasa.py`), modelos `.stl` y proyectos `.3mf` para impresora FlashForge AD5X (PLA 1.75 mm). |

---

## Estructura del repositorio

```text
.
├── Carcasa_3D/                  # Script paramétrico en Blender, archivos .stl, .3mf y renders
├── Dashboard/                   # Panel web (index.html), PWA (sw.js, manifest.json) y server.js
├── Firmware/                    # Código C++ para Arduino Nano (AforoSense_Contador_Nano.ino)
├── iniciar_windows.bat          # Acceso directo para iniciar el servidor en Windows
├── iniciar_linux_mac.sh         # Script de inicio para Linux y macOS
├── LEEME.md                     # Guía rápida de instalación y credenciales
└── MEJORAS.md                   # Registro de mejoras técnicas implementadas
```

---

## Puesta en marcha rápida

1. **Cargar el firmware:** Abrir `Firmware/AforoSense_Contador_Nano/AforoSense_Contador_Nano.ino` en Arduino IDE y subirlo a la placa **Arduino Nano**.
   - Pines de entrada: `TRIG 3` / `ECHO 2`
   - Pines de salida: `TRIG 5` / `ECHO 4`
2. **Iniciar el servidor:** Ejecutar `iniciar_windows.bat` (en Windows) o `./iniciar_linux_mac.sh` (en Linux/macOS), o correr `node server.js` dentro de `Dashboard/`.
3. **Abrir el panel en PC:** Ingresar a `http://localhost:3001` en Google Chrome o Microsoft Edge, iniciar sesión y pulsar **Conectar** para vincular el Arduino por USB (mantener despejados los sensores ~2 s durante la calibración inicial).
4. **Conectar celulares:** Escanear el código QR desde la barra superior o ingresar a `https://<IP-LOCAL>:3444` para habilitar las notificaciones del sistema.
