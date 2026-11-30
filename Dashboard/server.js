const http = require('http');
const https = require('https');
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');

const PORT = 3001;
const HTTPS_PORT = 3444;
const PUBLIC_DIR = __dirname;

// Detectar IP local de la red Wi-Fi
function getLocalIP() {
  const nets = os.networkInterfaces();
  for (const name of Object.keys(nets)) {
    for (const net of nets[name]) {
      if (net.family === 'IPv4' && !net.internal) {
        return net.address;
      }
    }
  }
  return 'localhost';
}

// ==========================================================
// ACCESO: usuarios, clave y token de sesión
// ==========================================================
// Las cuentas viven en acceso.json (fuera de la lista de archivos públicos).
// La clave nunca se guarda en texto: solo su hash scrypt con sal.
// Para crear o cambiar una cuenta:   node server.js --clave <correo> <nueva_clave>
const ACCESS_FILE = path.join(PUBLIC_DIR, 'acceso.json');
const DEFAULT_USER = 'tiendachabela@aforosense.com';
const DEFAULT_PASS = '123456';
const TOKEN_TTL_MS = 12 * 60 * 60 * 1000;   // una jornada
const MAX_FAILS = 5;                         // intentos fallidos antes de bloquear
const LOCK_MS = 60 * 1000;                   // bloqueo de 1 minuto por IP

function hashPassword(pass, salt) {
  return crypto.scryptSync(pass, salt, 32).toString('hex');
}

function saveAccess(data) {
  fs.writeFileSync(ACCESS_FILE, JSON.stringify(data, null, 2), { mode: 0o600 });
}

function setUserPassword(data, correo, clave) {
  const salt = crypto.randomBytes(16).toString('hex');
  const email = correo.trim().toLowerCase();
  data.usuarios = (data.usuarios || []).filter(u => u.correo !== email);
  data.usuarios.push({ correo: email, sal: salt, hash: hashPassword(clave, salt) });
}

function loadAccess() {
  let data = null;
  try { data = JSON.parse(fs.readFileSync(ACCESS_FILE, 'utf8')); } catch (e) {}
  if (!data || !Array.isArray(data.usuarios) || !data.secreto) {
    data = { secreto: crypto.randomBytes(32).toString('hex'), usuarios: [] };
    setUserPassword(data, DEFAULT_USER, DEFAULT_PASS);
    saveAccess(data);
    console.warn(`[ACCESO] Se creó acceso.json con la cuenta ${DEFAULT_USER} / ${DEFAULT_PASS}.`);
    console.warn('[ACCESO] Cámbiala con:  node server.js --clave <correo> <nueva_clave>');
  }
  return data;
}

// Modo comando: cambiar clave y salir sin levantar el servidor
const claveArg = process.argv.indexOf('--clave');
if (claveArg !== -1) {
  const correo = process.argv[claveArg + 1];
  const clave = process.argv[claveArg + 2];
  if (!correo || !correo.includes('@') || !clave || clave.length < 6) {
    console.error('Uso: node server.js --clave <correo> <nueva_clave>   (clave de 6 caracteres o más)');
    process.exit(1);
  }
  const data = loadAccess();
  setUserPassword(data, correo, clave);
  // Cambiar el secreto invalida las sesiones abiertas con la clave anterior
  data.secreto = crypto.randomBytes(32).toString('hex');
  saveAccess(data);
  console.log(`[ACCESO] Clave guardada para ${correo.trim().toLowerCase()}. Las sesiones anteriores se cerraron.`);
  process.exit(0);
}

const access = loadAccess();

function signToken(correo) {
  const body = Buffer.from(JSON.stringify({ u: correo, exp: Date.now() + TOKEN_TTL_MS })).toString('base64url');
  const sig = crypto.createHmac('sha256', access.secreto).update(body).digest('base64url');
  return `${body}.${sig}`;
}

// Devuelve el correo del token si es válido y no venció; si no, null
function verifyToken(token) {
  if (typeof token !== 'string') return null;
  const [body, sig] = token.split('.');
  if (!body || !sig) return null;
  const expected = crypto.createHmac('sha256', access.secreto).update(body).digest('base64url');
  const a = Buffer.from(sig), b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;
  try {
    const data = JSON.parse(Buffer.from(body, 'base64url').toString('utf8'));
    if (!data.exp || data.exp < Date.now()) return null;
    if (!access.usuarios.some(u => u.correo === data.u)) return null;
    return data.u;
  } catch (e) { return null; }
}

function checkCredentials(correo, clave) {
  const email = String(correo || '').trim().toLowerCase();
  const user = access.usuarios.find(u => u.correo === email);
  // Se calcula el hash aunque el usuario no exista, para no revelar qué correos son válidos
  const salt = user ? user.sal : '00000000000000000000000000000000';
  const hash = Buffer.from(hashPassword(String(clave || ''), salt), 'hex');
  const ref = Buffer.from(user ? user.hash : '0'.repeat(64), 'hex');
  return user && crypto.timingSafeEqual(hash, ref) ? email : null;
}

function getRequestToken(req, parsedUrl) {
  const auth = req.headers.authorization || '';
  if (auth.startsWith('Bearer ')) return auth.slice(7);
  // EventSource no permite encabezados: el celular envía el token en la URL
  return parsedUrl.searchParams.get('token');
}

// Solo la laptop que tiene el Arduino puede publicar datos: la petición
// debe venir de esta misma máquina (localhost o una de sus IP).
function isFromThisMachine(req) {
  const addr = (req.socket.remoteAddress || '').replace(/^::ffff:/, '');
  if (addr === '127.0.0.1' || addr === '::1') return true;
  const nets = os.networkInterfaces();
  return Object.values(nets).some(list => list.some(n => n.address === addr));
}

// Intentos fallidos de inicio de sesión por IP
const loginFails = new Map();

function readJsonBody(req, res, maxBytes, onData) {
  let body = '';
  let tooBig = false;
  req.on('data', chunk => {
    body += chunk;
    if (body.length > maxBytes) { tooBig = true; req.destroy(); }
  });
  req.on('end', () => {
    if (tooBig) return;
    let payload;
    try { payload = JSON.parse(body); } catch (err) { payload = null; }
    if (!payload || typeof payload !== 'object') {
      sendJson(res, 400, { error: 'Datos no válidos' });
      return;
    }
    onData(payload);
  });
}

function sendJson(res, status, obj) {
  res.writeHead(status, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(obj));
}

// Campos que la laptop puede actualizar (el resto los controla el servidor)
const SYNC_FIELDS = ['aforo', 'entradas', 'salidas', 'distIn', 'distOut', 'umbralIn', 'umbralOut', 'aforoPico', 'horaPico',
  'dailyHourly', 'dailyHourlyExits', 'weeklyData', 'maxCap', 'sensorOnline'];

// Clientes móviles conectados (SSE)
let sseClients = [];
let latestTelemetry = {
  aforo: 0,
  entradas: 0,
  salidas: 0,
  distIn: -1,
  distOut: -1,
  aforoPico: 0,
  horaPico: "--:--",
  dailyHourly: {},
  weeklyData: {},
  maxCap: 30,
  dailyHourlyExits: {},
  sensorOnline: false,   // true solo mientras la laptop recibe datos del sensor
  lastLiveTs: 0,         // hora del último dato en vivo
  timestamp: Date.now()
};

function broadcastTelemetry() {
  const sseMessage = `data: ${JSON.stringify(latestTelemetry)}\n\n`;
  sseClients.forEach(client => {
    try { client.write(sseMessage); } catch (e) {}
  });
}

// Si la laptop deja de sincronizar (cerró la página, se colgó, se fue el Wi-Fi),
// se avisa a los celulares que los datos ya no son en vivo.
const SYNC_TIMEOUT_MS = 8000;
setInterval(() => {
  if (latestTelemetry.sensorOnline && Date.now() - latestTelemetry.lastLiveTs > SYNC_TIMEOUT_MS) {
    latestTelemetry.sensorOnline = false;
    latestTelemetry.timestamp = Date.now();
    console.log('[AVISO] La laptop dejó de enviar datos: sensor marcado como desconectado.');
    broadcastTelemetry();
  }
}, 2000);

// Mantiene abiertas las conexiones SSE de los celulares
setInterval(() => {
  sseClients.forEach(client => {
    try { client.write(': ping\n\n'); } catch (e) {}
  });
}, 15000);

const mimeTypes = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon'
};

function handleRequest(req, res) {
  // Sin encabezados CORS: la página y la API salen del mismo servidor, así
  // otras páginas abiertas en el navegador no pueden llamar a la API.
  const parsedUrl = new URL(req.url, 'http://localhost');
  const pathname = parsedUrl.pathname;

  // 0. Inicio de sesión: valida correo y clave y entrega un token
  if (pathname === '/api/login' && req.method === 'POST') {
    const ip = (req.socket.remoteAddress || '').replace(/^::ffff:/, '');
    const fails = loginFails.get(ip);
    if (fails && fails.count >= MAX_FAILS && Date.now() - fails.last < LOCK_MS) {
      const wait = Math.ceil((LOCK_MS - (Date.now() - fails.last)) / 1000);
      sendJson(res, 429, { error: `Demasiados intentos. Espera ${wait} s.` });
      return;
    }
    readJsonBody(req, res, 4096, payload => {
      const correo = checkCredentials(payload.correo, payload.clave);
      if (!correo) {
        const f = loginFails.get(ip) || { count: 0, last: 0 };
        if (Date.now() - f.last > LOCK_MS) f.count = 0;
        f.count++; f.last = Date.now();
        loginFails.set(ip, f);
        console.log(`[ACCESO] Intento fallido desde ${ip}`);
        sendJson(res, 401, { error: 'Correo o contraseña incorrectos.' });
        return;
      }
      loginFails.delete(ip);
      console.log(`[ACCESO] Sesión iniciada: ${correo} desde ${ip}`);
      sendJson(res, 200, { token: signToken(correo), correo });
    });
    return;
  }

  // Comprueba si el token guardado en el navegador sigue siendo válido
  if (pathname === '/api/session') {
    const user = verifyToken(getRequestToken(req, parsedUrl));
    sendJson(res, user ? 200 : 401, user ? { correo: user } : { error: 'Sesión no válida' });
    return;
  }

  // 1. Endpoint SSE para celulares (Flujo en Vivo)
  if (pathname === '/api/stream') {
    if (!verifyToken(getRequestToken(req, parsedUrl))) {
      sendJson(res, 401, { error: 'Sesión no válida' });
      return;
    }
    res.writeHead(200, {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache, no-transform',
      'Connection': 'keep-alive'
    });

    // Enviar estado actual de inmediato al conectar el celular
    res.write(`data: ${JSON.stringify(latestTelemetry)}\n\n`);

    sseClients.push(res);
    req.on('close', () => {
      sseClients = sseClients.filter(c => c !== res);
    });
    return;
  }

  // 2. Endpoint de Sincronización: la Laptop transmite nuevas lecturas
  if (pathname === '/api/sync' && req.method === 'POST') {
    if (!verifyToken(getRequestToken(req, parsedUrl))) {
      sendJson(res, 401, { error: 'Sesión no válida' });
      return;
    }
    if (!isFromThisMachine(req)) {
      sendJson(res, 403, { error: 'Solo la laptop conectada al sensor puede enviar datos' });
      return;
    }
    readJsonBody(req, res, 256 * 1024, payload => {
      const now = Date.now();
      const clean = {};
      for (const key of SYNC_FIELDS) {
        if (payload[key] !== undefined) clean[key] = payload[key];
      }
      const online = clean.sensorOnline !== false;
      latestTelemetry = Object.assign(latestTelemetry, clean, { sensorOnline: online, timestamp: now });
      if (online) latestTelemetry.lastLiveTs = now;

      // Retransmitir al instante a todos los celulares conectados
      broadcastTelemetry();
      sendJson(res, 200, { status: 'ok', connectedClients: sseClients.length });
    });
    return;
  }

  // 3. Endpoint de Información de Red
  if (pathname === '/api/info') {
    const ip = getLocalIP();
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      ip: ip,
      port: PORT,
      httpsPort: HTTPS_PORT,
      mobileUrl: `http://${ip}:${PORT}`,
      mobileHttpsUrl: `https://${ip}:${HTTPS_PORT}`,
      connectedClients: sseClients.length
    }));
    return;
  }

  // 4. Servidor de Archivos Estáticos (index.html, imágenes, etc.)
  let safePath = pathname === '/' ? 'index.html' : pathname.replace(/^\//, '');
  let filePath = path.join(PUBLIC_DIR, safePath);

  // Seguridad: solo se sirven los archivos públicos de la app (nunca key.pem, cert.pem ni server.js)
  const PUBLIC_FILES = new Set(['index.html', 'sw.js', 'manifest.json']);
  const isPublic = PUBLIC_FILES.has(safePath) || /^assets\/[\w.\-]+$/.test(safePath);
  if (!isPublic || !filePath.startsWith(PUBLIC_DIR + path.sep)) {
    res.writeHead(403);
    res.end('Acceso denegado');
    return;
  }

  const ext = path.extname(filePath).toLowerCase();
  const contentType = mimeTypes[ext] || 'application/octet-stream';

  fs.readFile(filePath, (err, content) => {
    if (err) {
      if (err.code === 'ENOENT') {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('404 Archivo no encontrado');
      } else {
        res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('500 Error interno de servidor');
      }
    } else {
      res.writeHead(200, { 'Content-Type': contentType });
      res.end(content);
    }
  });
}

// 1. Servidor HTTP (Puerto 3001)
const httpServer = http.createServer(handleRequest);
httpServer.listen(PORT, '0.0.0.0', () => {
  const localIP = getLocalIP();
  console.log('===============================================================');
  console.log('  AFOROSENSE · SERVIDOR LOCAL Y MÓVIL EN RED (EQUIPO 2)');
  console.log('===============================================================');
  console.log(` -> Laptop (Panel Central):             http://localhost:${PORT}`);
  console.log(` -> Celular (Wi-Fi Estándar):           http://${localIP}:${PORT}`);
  console.log(` -> Celular (HTTPS / Notificaciones):   https://${localIP}:${HTTPS_PORT}`);
  console.log('===============================================================');
  console.log(' Notificaciones en el Centro de Notificaciones del Celular:');
  console.log(` 1. Entra desde tu celular a: https://${localIP}:${HTTPS_PORT}`);
  console.log(' 2. Acepta el certificado local ("Configuración avanzada -> Continuar").');
  console.log(' 3. En la pestaña Ajustes pulsa "Activar Notificaciones" y "Permitir".');
  console.log(' 4. ¡Las alertas llegarán a la barra de estado y centro de notificaciones!');
  console.log('===============================================================');
});

// 2. Servidor HTTPS (Puerto 3444 - Para habilitar Web Notifications en Android/iOS)
const keyPath = path.join(PUBLIC_DIR, 'key.pem');
const certPath = path.join(PUBLIC_DIR, 'cert.pem');
if (fs.existsSync(keyPath) && fs.existsSync(certPath)) {
  try {
    const sslOptions = {
      key: fs.readFileSync(keyPath),
      cert: fs.readFileSync(certPath)
    };
    const httpsServer = https.createServer(sslOptions, handleRequest);
    httpsServer.listen(HTTPS_PORT, '0.0.0.0', () => {
      console.log(`[HTTPS] Servidor seguro activo en puerto ${HTTPS_PORT} para Notificaciones Móviles.`);
    });
  } catch (err) {
    console.warn('[HTTPS] No se pudo iniciar el servidor HTTPS:', err.message);
  }
}
