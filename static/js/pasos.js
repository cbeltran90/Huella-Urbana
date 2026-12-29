/* Revisa cada paso de un asistente antes de avanzar (publicar hallazgo, extravío, adopción).
 *
 * Cada paso es un elemento con data-paso="N". Dentro, los campos obligatorios llevan
 * data-requerido="<mensaje>" (el mismo mensaje que da el servidor). Los campos de fotos se
 * revisan siempre: peso y formato de cada una, lo que pesan juntas (data-peso-total, que pone
 * static/js/subida.js) y data-maximo="N" (con data-mensaje-maximo) si tiene tope.
 * Un campo con data-patron="<expresión>" (y data-mensaje-patron) tiene que cumplirla si no
 * está vacío. Un campo oculto con data-marcar="<id>" pinta de rojo ese elemento (el mapa).
 *
 * El botón "Siguiente" llama a revisarPaso(formulario, paso) y avanza solo si devuelve true.
 * Si falta algo, muestra el mensaje debajo del campo, lo marca en rojo y pone el cursor ahí.
 * Los campos ocultos a la vista (por ejemplo, los datos del animal cuando se elige una ficha)
 * no se revisan. El servidor vuelve a revisar todo al publicar.
 */
(function () {
  // Como apps/imagenes/procesamiento.py (un test compara los mensajes).
  const MAX_BYTES = 10 * 1024 * 1024;
  const TIPOS = ["image/jpeg", "image/png", "image/webp"];
  const MENSAJE_PESO = "La imagen supera los 10 MB.";
  const MENSAJE_TIPO = "Formato no permitido (usá JPEG, PNG o WEBP).";
  // El límite de subida de Caddy (request_body max_size en los dos Caddyfile; un test lo
  // compara). Se usa un poco menos, para dejar lugar al resto de los datos del formulario.
  const LIMITE_DEL_SERVIDOR = 20 * 1024 * 1024;
  const MAX_TOTAL = LIMITE_DEL_SERVIDOR * 0.95;
  const MENSAJE_TOTAL =
    "Las fotos pesan demasiado para subirlas juntas. Probá con menos fotos o con fotos más livianas.";
  const RECUADRO_ROJO = ["ring-2", "ring-error-texto"];
  const REVISABLES = '[data-requerido], [data-patron], input[type="file"]';

  function visible(campo) {
    const elemento = campo.type === "hidden" ? campo.parentElement : campo;
    return elemento && elemento.getClientRects().length > 0;
  }

  function problema(campo) {
    if (campo.type === "file") {
      const archivos = [...campo.files];
      if (!archivos.length) return campo.dataset.requerido || "";
      const maximo = Number(campo.dataset.maximo || 0);
      if (maximo && archivos.length > maximo) return campo.dataset.mensajeMaximo || "";
      if (archivos.some((archivo) => archivo.size > MAX_BYTES)) return MENSAJE_PESO;
      if (archivos.some((archivo) => archivo.type && !TIPOS.includes(archivo.type))) {
        return MENSAJE_TIPO;
      }
      // Lo que van a pesar juntas, ya achicadas (lo calcula static/js/subida.js al elegirlas).
      if (Number(campo.dataset.pesoTotal || 0) > MAX_TOTAL) return MENSAJE_TOTAL;
      return "";
    }
    const valor = campo.value.trim();
    if (campo.dataset.requerido !== undefined && !valor) return campo.dataset.requerido;
    if (campo.dataset.patron && valor && !new RegExp(campo.dataset.patron).test(valor)) {
      return campo.dataset.mensajePatron || "";
    }
    return "";
  }

  function recuadro(campo) {
    return campo.dataset.marcar ? document.getElementById(campo.dataset.marcar) : null;
  }

  // Saca el error del navegador y también el que había dado el servidor para ese campo.
  function limpiar(campo) {
    document.getElementById(`${campo.id}_error_paso`)?.remove();
    document.getElementById(`${campo.id}_error`)?.remove();
    campo.removeAttribute("aria-invalid");
    recuadro(campo)?.classList.remove(...RECUADRO_ROJO);
  }

  function mostrar(campo, mensaje) {
    limpiar(campo);
    const aviso = document.createElement("p");
    aviso.id = `${campo.id}_error_paso`;
    aviso.className = "error-campo mt-1 outline-none";
    aviso.tabIndex = -1;
    aviso.textContent = mensaje;
    campo.parentElement.append(aviso);
    campo.setAttribute("aria-invalid", "true");
    campo.setAttribute("aria-describedby", aviso.id);
    recuadro(campo)?.classList.add(...RECUADRO_ROJO);
    return aviso;
  }

  function revisarPaso(formulario, paso) {
    const contenedor = formulario.querySelector(`[data-paso="${paso}"]`);
    if (!contenedor) return true;
    let primero = null;
    contenedor.querySelectorAll(REVISABLES).forEach((campo) => {
      if (!visible(campo)) return;
      const mensaje = problema(campo);
      if (mensaje) {
        const aviso = mostrar(campo, mensaje);
        if (!primero) primero = { campo, aviso };
      } else {
        limpiar(campo);
      }
    });
    if (!primero) return true;
    const sinAnimacion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    primero.aviso.scrollIntoView({
      behavior: sinAnimacion ? "auto" : "smooth",
      block: "center",
    });
    // Un campo oculto (la ubicación) no recibe el cursor: va al mensaje.
    const destino = primero.campo.type === "hidden" ? primero.aviso : primero.campo;
    destino.focus({ preventScroll: true });
    return false;
  }

  // Apenas se corrige un campo, se va su error.
  document.addEventListener("change", (evento) => revisarAlCambiar(evento.target));
  document.addEventListener("input", (evento) => revisarAlCambiar(evento.target));

  function revisarAlCambiar(campo) {
    if (!(campo instanceof HTMLElement) || !campo.matches(REVISABLES)) return;
    if (!campo.closest("[data-paso]")) return;
    if (!problema(campo)) limpiar(campo);
  }

  window.revisarPaso = revisarPaso;
})();
