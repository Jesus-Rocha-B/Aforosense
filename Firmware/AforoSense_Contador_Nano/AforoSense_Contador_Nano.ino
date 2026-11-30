// =====================================================================
//  AforoSense · Contador de personas
//  Arduino Nano + 2 × HC-SR04 (Puerta 1 = entrada, Puerta 2 = salida)
//
//  Salida serie (9600 baudios), una línea por ciclo (~12 por segundo):
//      personas,entradas,salidas,distIn,distOut,umbralIn,umbralOut
//  distIn / distOut en cm; -1 = sin eco (nada dentro del alcance).
//  umbralIn / umbralOut: distancia (cm) por debajo de la cual se detecta
//  a alguien en cada sensor, calculada con la calibración automática.
//  Es el formato que lee el dashboard (index.html → parseSerialLine).
//
//  Calibración automática (2026-11-15):
//   Al encender, cada sensor mide el fondo vacío (marco de enfrente, pared)
//   y fija su umbral = fondo − MARGEN_CM (máx. UMBRAL_MAX_CM). Así funciona
//   igual en la puerta de 75 cm que en una mesa de pruebas. Si algo queda
//   fijo delante de un sensor más de RECAL_MS, se toma como nuevo fondo.
//   Al calibrar, NO debe haber nadie delante de los sensores (~2 s).
//
//  Cambios respecto a la versión anterior (para evitar conteos falsos):
//   1. Una persona solo cuenta tras DETECT_N lecturas seguidas detectando.
//   2. El paso solo se libera tras LIBRE_N lecturas seguidas libres, así
//      una lectura suelta (186 → 14 → 186 …) ya no suma otra vez.
//   3. Las lecturas menores a MIN_CM (rebotes basura del HC-SR04) se ignoran.
//   4. Los sensores se disparan por turnos con PAUSA_MS entre ellos para
//      que uno no reciba el eco del otro.
//
//  Más sensibilidad (2026-11-19): con 2 lecturas SEGUIDAS a ~8 por segundo,
//  una persona que pasaba rápido (o con ropa que absorbe el eco y da una
//  lectura perdida) no se contaba. Ahora:
//   - Se mide más rápido (~12 por segundo): PAUSA_MS 60 → 30 y alcance
//     máximo 4 m → 2.5 m (la puerta mide 75 cm, no hace falta esperar más).
//   - Cuenta con 2 detecciones de las últimas 3 lecturas (VENTANA_N): un
//     eco perdido en medio del paso ya no anula la detección, y una
//     lectura suelta sigue sin contar.
//   - MARGEN_CM 15 → 10: detecta también a quien pasa más cerca del lado
//     opuesto del marco.
// =====================================================================

// --- Pines (los mismos del sketch anterior; verifica con tu cableado) ---
const byte TRIG_ENTRADA = 3;
const byte ECHO_ENTRADA = 2;
const byte TRIG_SALIDA  = 5;
const byte ECHO_SALIDA  = 4;
const byte LED_ENTRADA  = 8;
const byte LED_SALIDA   = 9;

// --- Ajustes de detección ---
// El umbral de cada sensor se calcula al encender (ver calibrar()).
const int  UMBRAL_MAX_CM = 70;   // tope: en la puerta de 75 cm nadie pasa más lejos
const int  UMBRAL_MIN_CM = 20;   // nunca por debajo de esto
const int  MARGEN_CM     = 10;   // cuánto más cerca que el fondo debe estar alguien
const byte CAL_N         = 15;   // lecturas para medir el fondo
const unsigned long RECAL_MS = 10000UL; // ocupado fijo este tiempo → recalibrar
const unsigned long LEJOS_MS = 3000UL;  // más lejos que el fondo este tiempo → recalibrar
const int  MIN_CM    = 8;     // por debajo: lectura basura, se ignora
const byte DETECT_N  = 2;     // detecciones dentro de la ventana para contar una persona
const byte VENTANA_N = 3;     // últimas lecturas que se miran (máx. 8)
const byte LIBRE_N   = 3;     // lecturas seguidas para liberar el paso
const unsigned long PAUSA_MS   = 30;     // entre disparos de sensores
const unsigned long TIMEOUT_US = 15000UL; // ~2.5 m de alcance máximo
const unsigned long LED_MS     = 500;

// --- Estado de cada puerta ---
struct Puerta {
  byte trig, echo, led;
  byte seguidasDetect;
  byte historial;            // bit 0 = última lectura; 1 = detectó
  byte seguidasLibre;
  bool ocupada;
  long ultimaDist;
  unsigned long apagarLed;
  int umbral;                // cm, calculado por calibrar()
  long fondo;                // cm, -1 = nada al alcance
  unsigned long detectDesde; // inicio de la detección continua actual
  unsigned long lejosDesde;  // desde cuándo mide más lejos que el fondo (0 = no)
};

Puerta entrada = { TRIG_ENTRADA, ECHO_ENTRADA, LED_ENTRADA, 0, 0, 0, false, -1, 0, UMBRAL_MAX_CM, -1, 0, 0 };
Puerta salida  = { TRIG_SALIDA,  ECHO_SALIDA,  LED_SALIDA,  0, 0, 0, false, -1, 0, UMBRAL_MAX_CM, -1, 0, 0 };

unsigned long personasDentro = 0;
unsigned long entradasTotal  = 0;
unsigned long salidasTotal   = 0;

long medirCM(byte trig, byte echo) {
  digitalWrite(trig, LOW);
  delayMicroseconds(3);
  digitalWrite(trig, HIGH);
  delayMicroseconds(10);
  digitalWrite(trig, LOW);
  unsigned long us = pulseIn(echo, HIGH, TIMEOUT_US);
  if (us == 0) return -1;
  return (long)(us / 58UL);
}

// Mide el fondo vacío y fija el umbral. Se usa la superficie MÁS CERCANA que
// aparece seguido (percentil 20), no la mediana: si el sensor ve dos
// superficies alternadas (p. ej. 75 y 139 cm), el fondo es 75 y ese eco
// ya no se cuenta como persona.
void calibrar(Puerta &p) {
  long v[CAL_N];
  byte n = 0;
  for (byte i = 0; i < CAL_N; i++) {
    long d = medirCM(p.trig, p.echo);
    if (d >= MIN_CM) v[n++] = d;
    delay(PAUSA_MS);
  }
  // Ordenar las lecturas válidas (pocas: inserción basta)
  for (byte i = 1; i < n; i++) {
    long x = v[i]; int j = i - 1;
    while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; }
    v[j + 1] = x;
  }
  // Menos de la mitad con eco: no hay nada al alcance
  if (n < CAL_N / 2) {
    p.fondo = -1;
    p.umbral = UMBRAL_MAX_CM;
  } else {
    p.fondo = v[n / 5];
    long u = p.fondo - MARGEN_CM;
    if (u > UMBRAL_MAX_CM) u = UMBRAL_MAX_CM;
    if (u < UMBRAL_MIN_CM) u = UMBRAL_MIN_CM;
    p.umbral = (int)u;
  }
  p.seguidasDetect = 0;
  p.historial = 0;
  p.seguidasLibre = 0;
  p.ocupada = false;
  p.lejosDesde = 0;
}

void imprimirCalibracion(const char *nombre, Puerta &p) {
  // El dashboard ignora esta línea (no empieza con un número)
  Serial.print(F("calibracion,")); Serial.print(nombre);
  Serial.print(F(",fondo=")); Serial.print(p.fondo);
  Serial.print(F(",umbral=")); Serial.println(p.umbral);
}

// Mide la puerta y devuelve true solo en el instante en que se confirma
// el paso de una persona nueva.
bool actualizarPuerta(Puerta &p) {
  long d = medirCM(p.trig, p.echo);
  p.ultimaDist = d;

  // 0 < d < MIN_CM: lectura basura, no cambia nada
  if (d >= 0 && d < MIN_CM) return false;

  bool detecta = (d >= MIN_CM && d < p.umbral);
  const byte mascara = (1 << VENTANA_N) - 1;
  p.historial = ((p.historial << 1) | (detecta ? 1 : 0)) & mascara;

  if (detecta) {
    p.seguidasLibre = 0;
    if (p.seguidasDetect == 0) p.detectDesde = millis();
    if (p.seguidasDetect < 255) p.seguidasDetect++;

    // Detecciones dentro de la ventana (2 de las últimas 3)
    byte n = 0;
    for (byte b = p.historial; b; b >>= 1) n += b & 1;
    if (!p.ocupada && n >= DETECT_N) {
      p.ocupada = true;
      digitalWrite(p.led, HIGH);
      p.apagarLed = millis() + LED_MS;
      return true;
    }
  } else {
    // Paso libre (sin eco o más lejos que el umbral)
    p.seguidasDetect = 0;
    if (p.seguidasLibre < 255) p.seguidasLibre++;
    if (p.ocupada && p.seguidasLibre >= LIBRE_N) {
      p.ocupada = false;
      p.historial = 0;   // la próxima persona empieza de cero
    }
  }
  return false;
}

void imprimirReporte() {
  Serial.print(personasDentro);  Serial.print(',');
  Serial.print(entradasTotal);   Serial.print(',');
  Serial.print(salidasTotal);    Serial.print(',');
  Serial.print(entrada.ultimaDist); Serial.print(',');
  Serial.print(salida.ultimaDist);  Serial.print(',');
  Serial.print(entrada.umbral);    Serial.print(',');
  Serial.println(salida.umbral);
}

// Algo quedó fijo delante del sensor (se movió el equipo, una caja, la puerta
// abierta): pasado RECAL_MS se toma como el nuevo fondo.
// Al revés: lo que se tomó como fondo se fue (la persona que estuvo parada
// se retiró) y ahora el sensor ve más lejos: se vuelve a medir el fondo.
void recalibrarSiToca(Puerta &p, const char *nombre) {
  bool fijo = p.ocupada && p.seguidasDetect >= DETECT_N && millis() - p.detectDesde > RECAL_MS;

  long d = p.ultimaDist;
  bool masLejos = p.fondo > 0 && !p.ocupada &&
                  (d == -1 || d > p.fondo + MARGEN_CM) &&
                  p.umbral < UMBRAL_MAX_CM;
  if (!masLejos) p.lejosDesde = 0;
  else if (p.lejosDesde == 0) p.lejosDesde = millis();
  bool seFue = masLejos && millis() - p.lejosDesde > LEJOS_MS;

  if (fijo || seFue) {
    calibrar(p);
    imprimirCalibracion(nombre, p);
  }
}

void apagarLedSiToca(Puerta &p) {
  if ((long)(millis() - p.apagarLed) >= 0) digitalWrite(p.led, LOW);
}

void setup() {
  pinMode(TRIG_ENTRADA, OUTPUT);
  pinMode(ECHO_ENTRADA, INPUT);
  pinMode(TRIG_SALIDA, OUTPUT);
  pinMode(ECHO_SALIDA, INPUT);
  pinMode(LED_ENTRADA, OUTPUT);
  pinMode(LED_SALIDA, OUTPUT);

  Serial.begin(9600);
  // El dashboard ignora esta cabecera (contiene "personas,entradas")
  Serial.println(F("personas,entradas,salidas,distIn,distOut,umbralIn,umbralOut"));
  delay(500);   // deja estabilizar los sensores
  calibrar(entrada);
  calibrar(salida);
  imprimirCalibracion("entrada", entrada);
  imprimirCalibracion("salida", salida);
  imprimirReporte();
}

void loop() {
  if (actualizarPuerta(entrada)) {
    personasDentro++;
    entradasTotal++;
  }
  delay(PAUSA_MS);   // deja que se apague el eco antes del otro sensor

  if (actualizarPuerta(salida)) {
    if (personasDentro > 0) personasDentro--;
    salidasTotal++;
  }

  apagarLedSiToca(entrada);
  apagarLedSiToca(salida);
  recalibrarSiToca(entrada, "entrada");
  recalibrarSiToca(salida, "salida");

  imprimirReporte();
  delay(PAUSA_MS);
}
