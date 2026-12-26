/* Lleva la pantalla al primer error de un formulario.
 *
 * Al abrir una página que volvió con errores (un dato mal cargado o que falta), baja hasta el
 * primer error visible y pone el cursor en su campo, para que se vea por qué no se pudo seguir
 * o guardar. Los errores son los mensajes de campo (.error-campo) y los avisos de error
 * (.aviso-error con role="alert"). Si no hay ninguno visible, no hace nada.
 */
(function () {
  const ERRORES = '.error-campo, .aviso-error[role="alert"]';
  const CAMPOS = 'input:not([type="hidden"]), select, textarea';

  function visible(elemento) {
    return elemento.getClientRects().length > 0;
  }

  // El campo del error: el que Django (o la plantilla) marcó como inválido en el mismo bloque.
  function campoDe(error) {
    const bloque = error.parentElement;
    if (!bloque) return null;
    return (
      [...bloque.querySelectorAll(CAMPOS)].find(
        (campo) => campo.getAttribute("aria-invalid") === "true",
      ) || null
    );
  }

  function irAlPrimerError() {
    const error = [...document.querySelectorAll(ERRORES)].find(visible);
    if (!error) return;
    const sinAnimacion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    error.scrollIntoView({ behavior: sinAnimacion ? "auto" : "smooth", block: "center" });
    const destino = campoDe(error) || error;
    if (destino === error && !error.hasAttribute("tabindex")) {
      error.setAttribute("tabindex", "-1"); // un mensaje no recibe el cursor si no
    }
    destino.focus({ preventScroll: true });
  }

  // Se carga con "defer" después de Alpine: al llegar acá los pasos del asistente ya están
  // mostrados u ocultos. El cuadro siguiente asegura que la página ya esté dibujada.
  document.addEventListener("DOMContentLoaded", () => requestAnimationFrame(irAlPrimerError));
})();
