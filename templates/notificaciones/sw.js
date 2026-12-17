{% load static %}// Service worker de Huella Urbana: muestra los avisos push y abre la página al tocarlos.
const URL_POR_DEFECTO = "{% url 'notificaciones:mis_avisos' %}";
const ICONO = "{% static 'img/icon-192.png' %}";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// El push llega como JSON: {"titulo": ..., "mensaje": ..., "url": ...}.
self.addEventListener("push", (event) => {
  let datos = {};
  if (event.data) {
    try {
      datos = event.data.json();
    } catch (error) {
      datos = { titulo: event.data.text() };
    }
  }
  event.waitUntil(
    self.registration.showNotification(datos.titulo || "Huella Urbana", {
      body: datos.mensaje || "",
      icon: ICONO,
      data: { url: datos.url || URL_POR_DEFECTO },
    }),
  );
});

// Al tocar el aviso abre su página; solo direcciones del propio sitio.
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  let destino = new URL(URL_POR_DEFECTO, self.location.origin);
  try {
    const pedido = new URL(event.notification.data.url, self.location.origin);
    if (pedido.origin === self.location.origin) {
      destino = pedido;
    }
  } catch (error) {
    // Dirección inválida: queda la de por defecto.
  }
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((ventanas) => {
      for (const ventana of ventanas) {
        if (ventana.url === destino.href && "focus" in ventana) {
          return ventana.focus();
        }
      }
      return self.clients.openWindow(destino.href);
    }),
  );
});
