# AforoSense · Carcasa imprimible (v0.2)

## Impresora y perfil
Perfil tomado de un proyecto real de esta impresora (USB, `innova proyecto-leo`) y ajustado para piezas de encaje:

| Ajuste | Valor | Motivo |
|---|---|---|
| Impresora | Flashforge AD5X, boquilla 0.4 mm | Del perfil |
| Área de impresión | 220 × 220 × 220 mm | Del perfil |
| Placa | PEI texturizada, 60 °C | Del perfil |
| Filamento | Flashforge Generic HS PLA, 220 °C (ranura 1, negro) | Del perfil |
| Altura de capa | 0.20 mm (primera capa 0.25) | Del perfil |
| Ancho de línea | 0.42 mm | Del perfil |
| **Perímetros** | **5** (antes 2) | Paredes de 2 mm macizas |
| **Capas inferiores** | **10** (antes 3) | Piso y tapas de 2 mm macizos |
| Relleno | 20 % | Solo afecta zonas gruesas |
| **Soportes** | **Desactivados** (antes árbol automático) | Ninguna pieza los necesita |
| **Velocidad perímetro exterior** | **150 mm/s** (antes 200) | Medidas más exactas en los encajes |
| Costura | Atrás | Que no quede en el frente |

Los cambios en negrita son sobre el perfil base. El nombre del perfil en el proyecto es `AforoSense 0.20mm @FF AD5X`.

## Archivos para imprimir (en orden)

| Archivo | Tiempo | Material | Qué comprueba |
|---|---|---|---|
| `AforoSense_prueba_sensor.3mf` | 15 min | 7 g | Qué diámetro de agujero sujeta firme los transductores (16.4 / 16.7 / 17.0) |
| `AforoSense_prueba_central.3mf` | 32 min | 22 g | Que el shield entra en los rieles y el USB-C calza con la salida |
| `AforoSense_kit_AD5X.3mf` | 5 h 1 min | 207 g | Kit completo (10 piezas en una placa) |

Tiempos y gramos calculados por Orca Slicer 2.4.2 con el perfil de arriba.

En FlashForge Studio u Orca Slicer: Archivo → Abrir proyecto → elegir el `.3mf` → Laminar.

## Diseño modular

Cada bloque es un módulo independiente: **base abierta por arriba + tapa propia**, y se atornilla al marco de la puerta por su pared trasera (2 tornillos). Los módulos no dependen unos de otros para sostenerse.

| Unión | Cómo se hace | Se puede desarmar |
|---|---|---|
| Tapa → base | Labio que centra + **2 tornillos M3 × 8** en diagonal, en postes colgantes de esquina | Sí, las veces que haga falta |
| Bloque → bloque (mismo marco) | Cuello con collar de tope: entra 3 mm en cada bloque, separación fija de 20 mm | Sí, se saca deslizando |
| Bloque → bloque (dos marcos) | Pasacable en cada abertura + cable de 4 hilos | Sí |
| Electrónica → central | Cables Dupont a los headers del shield | Sí |

**Tornillería total:** 6 tornillos M3 × 8 para las tapas (autorroscantes o normales, hacen rosca en el agujero guía de 2.5 mm) y 6 tornillos de ~Ø 3.5 para fijar los bloques al marco.

Los postes de las tapas miden 12 mm y cuelgan de la esquina con un apoyo a 45°: se imprimen sin soportes y no llegan al piso, así no estorban a la electrónica.

**Orden de armado:** fijar las bases al marco → colocar electrónica → pasar los cables por el cuello y fijarlos con brida → atornillar las tapas.

## Cómo queda sujeto cada componente

| Componente | Qué lo sujeta | Juego |
|---|---|---|
| HC-SR04 | Los transductores encajan en los agujeros (son los que centran la placa); dos nervios de la tapa empujan los extremos de la placa contra el frente; repisas debajo como apoyo | ~0.1–0.2 mm con el agujero elegido; 0.2 mm atrás |
| Shield + Nano | Rieles a ambos lados, tope abajo, nervio de la tapa arriba | 0.2 mm de grosor; 0.5 mm de lado y arriba |
| Cables | Brida en el anclaje junto a cada abertura, cables en plano | Ninguno |

**Placa de prueba:** cada fila tiene un diámetro distinto (1 punto = 16.4, 2 puntos = 16.7, 3 puntos = 17.0). El par más chico en el que los transductores entran sin forzar es el que se usa. Si no es el de 2 puntos, se cambia `TRANS_HOLE` en `generar_carcasa.py` y se regenera.

## Piezas del kit (`stl/`)

| Archivo | Cant. | Medida (mm) | Uso |
|---|---|---|---|
| `sensor_entrada_base.stl` | 1 | 100 × 50 × 40 | Sensor de la puerta 1 (puerto hacia +X) |
| `sensor_salida_base.stl` | 1 | 100 × 50 × 40 | Sensor de la puerta 2 (puerto hacia −X) |
| `sensor_tapa.stl` | 2 | 100 × 50 × 18 | Tapa atornillada; nervios que sujetan el HC-SR04 |
| `central_base.stl` | 1 | 100 × 50 × 66 | Nano + shield; salida USB por la base |
| `central_tapa.stl` | 1 | 100 × 50 × 6 | Tapa atornillada; nervio que traba el shield |
| `cuello.stl` | 1–2 | 23.5 × 17.5 × 30 con collar (hueco 15.5 × 9.5) | Une un sensor con el bloque central; el collar fija la separación en 20 mm |
| `pasacable.stl` | 0–2 | 26 × 20 × 7 | Tapa un puerto y deja pasar un cable de ~6 mm |
| `prueba_sensor.stl` | — | 59 × 67 × 2 | Placa de prueba: 3 pares de agujeros, marcados con 1, 2 y 3 puntos |
| `prueba_central.stl` | — | 100 × 50 × 15 | Parte baja del bloque central, de prueba |

## Medidas usadas

| Dato | Valor | Origen |
|---|---|---|
| Bloque sensor | 100 × 40 × 50 (largo × alto × profundidad) | Usuario |
| Bloque central | 100 × **66** × **50** | Usuario dio 60 de alto y 40 de profundidad; 66 porque el shield real mide 59 mm, 50 por espacio para los Dupont |
| Paredes / piso / tapa | 2.0 mm | Diseño (5 líneas de 0.42 mm) |
| Holgura de encastre | 0.25 mm por lado | Diseño |
| HC-SR04: placa | 45 × 20 × 1.6 (algunas fichas: 21 de alto) | Fichas de vendedores |
| HC-SR04: transductor | Ø 16 × 12 | Fichas de vendedores |
| HC-SR04: separación entre transductores | 26 entre centros | Medido por el usuario |
| Agujero de transductor | Ø 16.7 (casi a presión; confirmar con la placa de prueba) | Diseño |
| Shield (placa de expansión para Nano) | ~52 × 59 mm, con headers S/V/G y jack DC | Medido en fotos con regla |
| USB-C del Nano | Al centro del lado de 52 mm, al ras; tope a ~15.8 mm sobre el shield | Usuario + foto con regla |
| Jack DC del shield | 9 × 11 mm, ~12 mm a la derecha del USB-C, sobresale ~4 mm del borde | Fotos; tiene su propia abertura en la base |
| Rieles del shield | Separados 52.5 mm (aceptan 51.5–53.5), cubren 1 mm de cada borde | Diseño |
| Salida USB | 13 × 8 en la base | Diseño |
| LEDs | Sin agujeros: el equipo no lleva LEDs a la vista (`LED_X = ()`) | Usuario |
| Anclajes de brida | 1 por abertura de cables, túnel 3.6 × 2 (bridas de hasta 3 mm) | Diseño |
| Abertura lateral para cables | 20 × 14, centrada en la cara lateral | Cálculo: 4 cables Dupont por cuello; deja pasar 4 conectores sueltos (10.4 × 2.54) con holgura |
| Puerta | ~75 cm → `UMBRAL_CM = 60` en el firmware | Usuario |

## Cómo regenerar (en la laptop)
Las medidas están al inicio de `generar_carcasa.py`, y los ajustes de impresión en `AJUSTES_AFOROSENSE` de `empaquetar_3mf.py`.

    blender -b --factory-startup --python generar_carcasa.py

Eso regenera los STL y los tres proyectos 3MF. Blender solo se usa como motor de geometría.
