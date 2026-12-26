/* Barra de progreso al enviar un formulario con fotos.
 *
 * Se activa en los <form data-subida="<texto del botón mientras envía>">, por ejemplo
 * "Publicando…". Al enviar, el botón se desactiva y muestra ese texto (así no se envía dos
 * veces). Si hay fotos elegidas, el formulario se envía desde acá para poder mostrar cuánto
 * subió: "Subiendo fotos… 45 %" y, al llegar al 100 %, "Procesando las fotos…" (de esa parte
 * no hay porcentaje). Después la página sigue como en un envío común: a la página siguiente
 * si salió bien, o de vuelta al formulario con sus errores. Sin fotos, o sin JavaScript, el
 * formulario se envía como siempre.
 *
 * La barra es el fragmento componentes/_barra_subida.html, dentro del formulario.
 */
(function () {
  const SIN_CONEXION = "No se pudo subir. Revisá tu conexión y volvé a intentar.";
  const PROCESANDO = "Procesando las fotos…";
  const ANIMACION = ["motion-safe:animate-pulse"];

  function hayFotos(formulario) {
    return [...formulario.querySelectorAll('input[type="file"]')].some(
      (campo) => campo.files.length > 0,
    );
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
      partes.relleno.style.width = `${porcentaje}%`;
      partes.barra.setAttribute("aria-valuenow", String(porcentaje));
      partes.texto.textContent = `Subiendo fotos… ${porcentaje} %`;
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
      const datos = new FormData(formulario);
      if (boton && boton.name) datos.append(boton.name, boton.value);
      const destino = formulario.action;

      partes.error.hidden = true;
      partes.progreso.hidden = false;
      partes.relleno.classList.remove(...ANIMACION);
      caja.hidden = false;
      avance(0);
      anunciar("Subiendo fotos");

      const pedido = new XMLHttpRequest();
      pedido.open("POST", destino);
      let mitadAnunciada = false;

      pedido.upload.addEventListener("progress", (progreso) => {
        if (!progreso.lengthComputable) return;
        const porcentaje = Math.round((progreso.loaded / progreso.total) * 100);
        avance(porcentaje);
        if (porcentaje >= 50 && !mitadAnunciada) {
          mitadAnunciada = true;
          anunciar("Subiendo fotos, va por la mitad");
        }
      });

      pedido.upload.addEventListener("load", () => {
        partes.relleno.style.width = "100%";
        partes.relleno.classList.add(...ANIMACION);
        partes.barra.removeAttribute("aria-valuenow"); // sin porcentaje: no se sabe cuánto falta
        partes.texto.textContent = PROCESANDO;
        anunciar(PROCESANDO);
      });

      pedido.addEventListener("load", () => {
        // Si el servidor redirigió (salió bien), se va a esa página. Si respondió en la misma
        // dirección (el formulario con errores), se muestra esa respuesta tal cual.
        if (pedido.responseURL && pedido.responseURL !== destino) {
          window.location.assign(pedido.responseURL);
          return;
        }
        document.open();
        document.write(pedido.responseText);
        document.close();
      });

      function fallo() {
        partes.progreso.hidden = true;
        partes.error.textContent = SIN_CONEXION;
        partes.error.hidden = false;
        anunciar(SIN_CONEXION);
        if (boton) {
          boton.disabled = false;
          boton.textContent = textoDelBoton;
        }
      }
      pedido.addEventListener("error", fallo);
      pedido.addEventListener("abort", fallo);
      pedido.addEventListener("timeout", fallo);

      pedido.send(datos);
    });
  }

  document.querySelectorAll("form[data-subida]").forEach(preparar);
})();
