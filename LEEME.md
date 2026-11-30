# AforoSense · Contador de aforo

Contador de personas con Arduino Nano y dos sensores HC-SR04 (Puerta 1 = entrada, Puerta 2 = salida), con un panel web en la laptop que se replica en vivo a los celulares del mismo Wi-Fi.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `Dashboard/` | Panel web (`index.html`) y servidor local (`server.js`, Node.js sin dependencias) |
| `Firmware/AforoSense_Contador_Nano/` | Sketch del Arduino Nano |
| `Carcasa_3D/` | Carcasa imprimible: STL, proyectos 3MF para la FlashForge AD5X y script paramétrico de Blender |
| `MEJORAS.md` | Cambios realizados respecto a la versión anterior |

## Requisitos
- **Node.js 18 o superior** (https://nodejs.org). No hace falta `npm install`.
- **Google Chrome o Microsoft Edge** en la laptop: la conexión USB con el Nano usa Web Serial, que Firefox no tiene.
- Conexión a internet la primera vez (la página carga Chart.js y ExcelJS desde un CDN).
- Arduino IDE para cargar el firmware.

## Puesta en marcha
1. **Firmware:** abrir `Firmware/AforoSense_Contador_Nano/AforoSense_Contador_Nano.ino` en Arduino IDE, placa *Arduino Nano*, procesador *ATmega328P* (si falla la carga, probar *ATmega328P (Old Bootloader)*), y subir. Pines: entrada TRIG 3 / ECHO 2, salida TRIG 5 / ECHO 4.
2. **Servidor:** doble clic en `iniciar_windows.bat` (Windows) o ejecutar `./iniciar_linux_mac.sh`. También sirve `cd Dashboard` y `node server.js`.
3. Se abre `http://localhost:3001`. Ingresar con la cuenta por defecto:
   - Correo: `tiendachabela@aforosense.com`
   - Clave: `123456`
4. Pulsar **Conectar** y elegir el puerto del Nano. Al conectar, el Nano se reinicia y calibra cada sensor durante ~2 s: **no debe haber nadie delante de los sensores** en ese momento.
5. **Celulares:** botón del celular en la barra superior → escanear el QR. Para recibir notificaciones, usar la dirección `https://<IP>:3444` y aceptar el certificado local ("Configuración avanzada → Continuar").

## Credenciales incluidas

| Qué | Dónde | Valor |
|---|---|---|
| Cuenta del panel | `Dashboard/acceso.json` (clave guardada como hash scrypt) | `tiendachabela@aforosense.com` / `123456` |
| Certificado HTTPS local | `Dashboard/cert.pem` + `Dashboard/key.pem` | Autofirmado, CN `AforoSense`, vence el 02/11/2027 |

`acceso.json` también guarda el secreto que firma los tokens de sesión (duran 12 h). Es el mismo del equipo original, así que todos usan la misma cuenta. El servidor nunca sirve `acceso.json`, `key.pem`, `cert.pem` ni `server.js` por la web.

Para cambiar la clave (cierra las sesiones abiertas):

    cd Dashboard
    node server.js --clave tiendachabela@aforosense.com <nueva_clave>

Si se borra `acceso.json`, el servidor lo vuelve a crear con la cuenta y clave por defecto.

## Puertos
- `3001` HTTP (laptop y celulares)
- `3444` HTTPS (celulares con notificaciones; usa `cert.pem` / `key.pem`, autofirmados)

Si el firewall de Windows pregunta, permitir el acceso en redes privadas para que entren los celulares.
