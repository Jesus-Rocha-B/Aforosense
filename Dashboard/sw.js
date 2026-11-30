// ========================================================
// AforoSense Service Worker - Notificaciones Push & PWA
// ========================================================

const CACHE_NAME = 'aforosense-v3';

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

// Manejo de clic en la notificación del sistema en Android / iOS / PC
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if (client.url && 'focus' in client) {
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow('/');
      }
    })
  );
});

// Manejo de mensajes directos desde el cliente para mostrar notificaciones nativas en el sistema
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SHOW_NOTIFICATION') {
    const title = event.data.title || 'AforoSense';
    const options = Object.assign({
      icon: '/assets/murcielago.png',
      badge: '/assets/murcielago.png',
      vibrate: [400, 150, 400],
      renotify: true
    }, event.data.options || {});
    event.waitUntil(self.registration.showNotification(title, options));
  }
});

// Recepción de notificaciones push en segundo plano
self.addEventListener('push', (event) => {
  if (event.data) {
    try {
      const data = event.data.json();
      const title = data.title || 'AforoSense - Alerta de Aforo';
      const options = {
        body: data.body || 'Alerta en la tienda de Chabela',
        icon: '/assets/murcielago.png',
        badge: '/assets/murcielago.png',
        tag: data.tag || 'aforosense-alert',
        renotify: true,
        vibrate: data.vibrate || [400, 150, 400]
      };
      event.waitUntil(self.registration.showNotification(title, options));
    } catch (e) {
      console.warn('Error parsing push data', e);
    }
  }
});
