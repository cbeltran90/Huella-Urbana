// Activar los avisos push en este dispositivo.
(function () {
  const bloque = document.getElementById("push-dispositivo");
  if (!bloque) {
    return;
  }
  const clavePublica = bloque.dataset.clavePublica;
  const urlSuscribir = bloque.dataset.urlSuscribir;
  const csrf = bloque.dataset.csrf;
  const estado = bloque.querySelector("[data-estado]");
  const activar = bloque.querySelector("[data-activar]");

  const MENSAJES = {
    activos: "Los avisos están activos en este dispositivo.",
    inactivos: "Los avisos todavía no están activos en este dispositivo.",
    negado:
      "Bloqueaste los avisos en este navegador. Tus preferencias quedaron guardadas y los " +
      "avisos se van a ver en «Mis avisos». Para recibirlos acá, permití las notificaciones " +
      "desde la configuración del navegador.",
    ios:
      "Para recibir avisos push en iPhone o iPad tenés que agregar la aplicación a la " +
      "pantalla de inicio (Compartir → Agregar a inicio) y abrirla desde ahí.",
    sinSoporte:
      "Este navegador no permite recibir avisos push. Los vas a ver en «Mis avisos».",
    sinClave: "Los avisos push todavía no están disponibles en el sitio.",
    error: "No pudimos activar los avisos en este dispositivo. Probá de nuevo.",
  };

  function mostrar(texto, conBoton) {
    estado.textContent = texto;
    activar.hidden = !conBoton;
  }

  const esIOS =
    /iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const instalada =
    window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  const soporta =
    window.isSecureContext &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window;

  // La clave pública viene en base64 de URL; el navegador la pide como bytes.
  function claveEnBytes(base64) {
    const relleno = "=".repeat((4 - (base64.length % 4)) % 4);
    const normal = (base64 + relleno).replace(/-/g, "+").replace(/_/g, "/");
    return Uint8Array.from(atob(normal), (letra) => letra.charCodeAt(0));
  }

  async function registrarEnElServidor(suscripcion) {
    const respuesta = await fetch(urlSuscribir, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(suscripcion.toJSON()),
    });
    if (!respuesta.ok) {
      throw new Error("El servidor respondió " + respuesta.status);
    }
  }

  async function actualizar() {
    if (Notification.permission === "denied") {
      mostrar(MENSAJES.negado, false);
      return;
    }
    const registro = await navigator.serviceWorker.register("/sw.js");
    const suscripcion = await registro.pushManager.getSubscription();
    if (suscripcion) {
      // Se vuelve a enviar por si el navegador renovó las claves.
      await registrarEnElServidor(suscripcion);
      mostrar(MENSAJES.activos, false);
    } else {
      mostrar(MENSAJES.inactivos, true);
    }
  }

  if (esIOS && !instalada) {
    mostrar(MENSAJES.ios, false);
    return;
  }
  if (!soporta) {
    mostrar(MENSAJES.sinSoporte, false);
    return;
  }
  if (!clavePublica) {
    mostrar(MENSAJES.sinClave, false);
    return;
  }

  activar.addEventListener("click", async () => {
    activar.disabled = true;
    try {
      const permiso = await Notification.requestPermission();
      if (permiso === "granted") {
        const registro = await navigator.serviceWorker.ready;
        const suscripcion = await registro.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: claveEnBytes(clavePublica),
        });
        await registrarEnElServidor(suscripcion);
      }
      await actualizar();
    } catch (error) {
      mostrar(MENSAJES.error, true);
    } finally {
      activar.disabled = false;
    }
  });

  actualizar().catch(() => mostrar(MENSAJES.error, true));
})();