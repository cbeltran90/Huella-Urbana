/* Barra de progreso al enviar un formulario con fotos.
 *
 * Se activa en los <form data-subida="<texto del botón mientras envía>">, por ejemplo
 * "Publicando…". Al enviar, el botón se desactiva y muestra ese texto (así no se envía dos
 * veces). Si hay fotos elegidas, el formulario se envía desde acá:
 *   1. "Preparando las fotos…": cada foto de más de MAX_LADO se achica en el teléfono, como
 *      hace después el servidor (apps/imagenes/procesamiento.py). Así suben rápido y caben en
 *      el límite de subida del servidor.
 *   2. "Subiendo fotos… 45 %": lo que ya viajó.
 *   3. "Procesando las fotos…": el servidor las revisa (de esa parte no hay porcentaje).
 * Después la página sigue como en un envío común: a la página siguiente si salió bien, o de
 * vuelta al formulario con sus errores. Sin fotos, o sin JavaScript, el formulario se envía
 * como siempre.
 *
 * La barra es el fragmento componentes/_barra_subida.html, dentro del formulario.
 */
(function () {
  const SIN_CONEXION = "No se pudo subir. Revisá tu conexión y volvé a intentar.";
  // Caddy corta los envíos que superan su límite (request_body max_size) con un 413.
  const MUY_PESADAS =
    "Las fotos pesan demasiado para subirlas juntas. Probá con menos fotos o con fotos más livianas.";
  const ERROR_DEL_SERVIDOR =
    "No se pudo guardar por un problema del servidor. Probá de nuevo en unos minutos.";
  const PREPARANDO = "Preparando las fotos…";
  const PROCESANDO = "Procesando las fotos…";
  const ANIMACION = ["motion-safe:animate-pulse"];
  // Como apps/imagenes/procesamiento.py (un test compara el tamaño): el servidor deja las
  // fotos en ese lado máximo y en JPEG de calidad 85.
  const MAX_LADO = 1600;
  const CALIDAD = 0.85;

  function hayFotos(formulario) {
    return [...formulario.querySelectorAll('input[type="file"]')].some(
      (campo) => campo.files.length > 0,
    );
  }

  // Devuelve la foto achicada o, si no hace falta o no se puede, la original.
  async function achicar(archivo) {
    if (!archivo.type.startsWith("image/") || !window.createImageBitmap) return archivo;
    try {
      const imagen = await createImageBitmap(archivo, { imageOrientation: "from-image" });
      const escala = Math.min(1, MAX_LADO / Math.max(imagen.width, imagen.height));
      if (escala === 1) {
        imagen.close();
        return archivo; // ya es chica: va tal cual, sin recomprimirla
      }
      const lienzo = document.createElement("canvas");
      lienzo.width = Math.round(imagen.width * escala);
      lienzo.height = Math.round(imagen.height * escala);
      const dibujo = lienzo.getContext("2d");
      dibujo.fillStyle = "#ffffff"; // el JPEG no tiene transparencia: fondo blanco
      dibujo.fillRect(0, 0, lienzo.width, lienzo.height);
      dibujo.drawImage(imagen, 0, 0, lienzo.width, lienzo.height);
      imagen.close();
      const achicada = await new Promise((listo) => lienzo.toBlob(listo, "image/jpeg", CALIDAD));
      if (!achicada || achicada.size >= archivo.size) return archivo;
      const nombre = `${archivo.name.replace(/\.[^.]+$/, "")}.jpg`;
      return new File([achicada], nombre, { type: "image/jpeg" });
    } catch {
      return archivo; // un formato que el navegador no abre: lo revisa el servidor
    }
  }

  // Los datos del formulario, con cada foto achicada y en el mismo orden (el de los recortes).
  async function datosDelFormulario(formulario, boton) {
    const datos = new FormData(formulario);
    if (boton && boton.name) datos.append(boton.name, boton.value);
    for (const campo of formulario.querySelectorAll('input[type="file"]')) {
      if (!campo.name || !campo.files.length) continue;
      // Si ya se achicaron al elegirlas, se usan esas; si no, se achican ahora.
      const archivos = await (campo.achicadas || Promise.all([...campo.files].map(achicar)));
      datos.delete(campo.name);
      archivos.forEach((archivo) => datos.append(campo.name, archivo, archivo.name));
    }
    return datos;
  }

  function preparar(formulario) {
    const caja = formulario.querySelector("[data-barra-subida]");
    const partes = caja && {
      progreso: caja.querySelector("[data-barra-progreso]"),
      barra: caja.querySelector('[role="progressbar"]'),
      relleno: caja.querySelector("[data-barra-relleno]"),
      texto: caja.querySelector("[data-barra-texto]"),
      aviso: caja.querySelector("[data-barra-aviso]"),
      error: caja.querySelector("[data-barra-error]"),
    };

    function avance(porcentaje) {
      partes.relleno.classList.remove(...ANIMACION);
      partes.relleno.style.width = `${porcentaje}%`;
      partes.barra.setAttribute("aria-valuenow", String(porcentaje));
      partes.texto.textContent = `Subiendo fotos… ${porcentaje} %`;
    }

    // Un tramo sin porcentaje: la barra llena y con movimiento suave.
    function esperando(texto) {
      partes.relleno.style.width = "100%";
      partes.relleno.classList.add(...ANIMACION);
      partes.barra.removeAttribute("aria-valuenow"); // sin porcentaje: no se sabe cuánto falta
      partes.texto.textContent = texto;
      anunciar(texto);
    }

    // El lector de pantalla se entera de a tramos, no de cada número.
    function anunciar(texto) {
      partes.aviso.textContent = texto;
    }

    formulario.addEventListener("submit", (evento) => {
      if (evento.defaultPrevented) return;
      const boton = evento.submitter;
      const textoDelBoton = boton ? boton.textContent : "";
      if (boton) {
        boton.disabled = true;
        boton.textContent = formulario.dataset.subida;
      }
      if (!partes || !hayFotos(formulario) || !window.FormData) return; // envío común

      evento.preventDefault();
      const destino = formulario.action;

      function fallo(mensaje = SIN_CONEXION) {
        partes.progreso.hidden = true;
        partes.error.textContent = mensaje;
        partes.error.hidden = false;
        anunciar(mensaje);
        if (boton) {
          boton.disabled = false;
          boton.textContent = textoDelBoton;
        }
      }

      function enviar(datos) {
        const pedido = new XMLHttpRequest();
        pedido.open("POST", destino);
        let mitadAnunciada = false;

        pedido.upload.addEventListener("loadstart", () => {
          avance(0);
          anunciar("Subiendo fotos");
        });
        pedido.upload.addEventListener("progress", (progreso) => {
          if (!progreso.lengthComputable) return;
          const porcentaje = Math.round((progreso.loaded / progreso.total) * 100);
          avance(porcentaje);
          if (porcentaje >= 50 && !mitadAnunciada) {
            mitadAnunciada = true;
            anunciar("Subiendo fotos, va por la mitad");
          }
        });
        pedido.upload.addEventListener("load", () => esperando(PROCESANDO));

        pedido.addEventListener("load", () => {
          // Si el servidor rechazó el envío, se avisa y se puede volver a intentar, en vez de
          // dejar la pantalla en blanco con su respuesta.
          if (pedido.status === 413) {
            fallo(MUY_PESADAS);
            return;
          }
          if (pedido.status >= 400) {
            fallo(ERROR_DEL_SERVIDOR);
            return;
          }
          // Si el servidor redirigió (salió bien), se va a esa página. Si respondió en la
          // misma dirección (el formulario con errores), se muestra esa respuesta tal cual.
          if (pedido.responseURL && pedido.responseURL !== destino) {
            window.location.assign(pedido.responseURL);
            return;
          }
          document.open();
          document.write(pedido.responseText);
          document.close();
        });
        pedido.addEventListener("error", () => fallo());
        pedido.addEventListener("abort", () => fallo());
        pedido.addEventListener("timeout", () => fallo());

        pedido.send(datos);
      }

      partes.error.hidden = true;
      partes.progreso.hidden = false;
      caja.hidden = false;
      esperando(PREPARANDO);
      datosDelFormulario(formulario, boton).then(enviar, () => fallo());
    });
  }

  // Achica las fotos apenas se eligen: así el paso del asistente sabe cuánto van a pesar juntas
  // (data-peso-total, lo revisa static/js/pasos.js) y al publicar no hay que esperar.
  function achicarAlElegir(campo) {
    campo.addEventListener("change", () => {
      delete campo.dataset.pesoTotal;
      const elegidas = [...campo.files];
      if (!elegidas.length) {
        campo.achicadas = null;
        return;
      }
      const tanda = Promise.all(elegidas.map(achicar));
      campo.achicadas = tanda;
      tanda.then((archivos) => {
        if (campo.achicadas !== tanda) return; // eligieron otras mientras tanto
        campo.dataset.pesoTotal = String(archivos.reduce((total, a) => total + a.size, 0));
      });
    });
  }

  document.querySelectorAll("form[data-subida]").forEach((formulario) => {
    preparar(formulario);
    formulario.querySelectorAll('input[type="file"]').forEach(achicarAlElegir);
  });
})();
