// Avisos push en este dispositivo.
(function () {
  const bloque = document.getElementById("push-dispositivo");
  if (!bloque) {
    return;
  }
  const clavePublica = bloque.dataset.clavePublica;
  const urlSuscribir = bloque.dataset.urlSuscribir;
  const urlDesuscribir = bloque.dataset.urlDesuscribir;
  const csrf = bloque.dataset.csrf;
  const estado = bloque.querySelector("[data-estado]");
  const activar = bloque.querySelector("[data-activar]");
  const desactivar = bloque.querySelector("[data-desactivar]");

  const MENSAJES = {
    activos: "Los avisos están activos en este dispositivo.",
    inactivos: "Los avisos todavía no están activos en este dispositivo.",
    negado:
      "Los avisos están bloqueados en este navegador. Si estás en una ventana privada, abrí " +
      "el sitio en una ventana normal; si no, permití las notificaciones desde la " +
      "configuración del navegador. Tus preferencias quedaron guardadas y los avisos se van " +
      "a ver en «Mis avisos».",
    ios:
      "Para recibir avisos push en iPhone o iPad tenés que agregar la aplicación a la " +
      "pantalla de inicio (Compartir → Agregar a inicio) y abrirla desde ahí.",
    sinSoporte:
      "Este navegador no permite recibir avisos push. Los vas a ver en «Mis avisos».",
    sinClave: "Los avisos push todavía no están disponibles en el sitio.",
    error: "No pudimos cambiar los avisos en este dispositivo. Probá de nuevo.",
  };

  // boton: "activar", "desactivar" o null (ninguno).
  function mostrar(texto, boton) {
    estado.textContent = texto;
    activar.hidden = boton !== "activar";
    desactivar.hidden = boton !== "desactivar";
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

  async function enviar(url, cuerpo) {
    const respuesta = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(cuerpo),
    });
    if (!respuesta.ok) {
      throw new Error("El servidor respondió " + respuesta.status);
    }
  }

  async function actualizar() {
    if (Notification.permission === "denied") {
      mostrar(MENSAJES.negado, null);
      return;
    }
    const registro = await navigator.serviceWorker.register("/sw.js");
    const suscripcion = await registro.pushManager.getSubscription();
    if (suscripcion) {
      // Se vuelve a enviar por si el navegador renovó las claves.
      await enviar(urlSuscribir, suscripcion.toJSON());
      mostrar(MENSAJES.activos, "desactivar");
    } else {
      mostrar(MENSAJES.inactivos, "activar");
    }
  }

  if (esIOS && !instalada) {
    mostrar(MENSAJES.ios, null);
    return;
  }
  if (!soporta) {
    mostrar(MENSAJES.sinSoporte, null);
    return;
  }
  if (!clavePublica) {
    mostrar(MENSAJES.sinClave, null);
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
        await enviar(urlSuscribir, suscripcion.toJSON());
      }
      await actualizar();
    } catch (error) {
      mostrar(MENSAJES.error, "activar");
    } finally {
      activar.disabled = false;
    }
  });

  // 4A: quita el dispositivo; las preferencias y los demás dispositivos no cambian.
  desactivar.addEventListener("click", async () => {
    desactivar.disabled = true;
    try {
      const registro = await navigator.serviceWorker.ready;
      const suscripcion = await registro.pushManager.getSubscription();
      if (suscripcion) {
        await enviar(urlDesuscribir, { endpoint: suscripcion.endpoint });
        await suscripcion.unsubscribe();
      }
      await actualizar();
    } catch (error) {
      mostrar(MENSAJES.error, "desactivar");
    } finally {
      desactivar.disabled = false;
    }
  });

  actualizar().catch(() => mostrar(MENSAJES.error, "activar"));
})();