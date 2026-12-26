/* Lleva la pantalla al primer error de un formulario y marca los campos con error.
 *
 * Al abrir una página que volvió con errores (un dato mal cargado o que falta), baja hasta el
 * primer error visible y pone el cursor en su campo, para que se vea por qué no se pudo seguir
 * o guardar. Los errores son los mensajes de campo (.error-campo) y los avisos de error
 * (.aviso-error con role="alert"). Si no hay ninguno visible, no hace nada.
 *
 * Django marca con aria-invalid los campos con error que dibuja él, y el CSS los pinta de rojo.
 * Los campos escritos a mano en la plantilla no reciben esa marca: este script se la pone, si el
 * bloque del mensaje tiene un solo campo (si tiene varios, no se sabe cuál es y no marca nada).
 */
(function () {
  const ERRORES = '.error-campo, .aviso-error[role="alert"]';
  const CAMPOS = 'input:not([type="hidden"]), select, textarea';
  const MARCABLES =
    'input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]), select, textarea';

  function visible(elemento) {
    return elemento.getClientRects().length > 0;
  }

  function marcarCampo(error) {
    const bloque = error.parentElement;
    if (!bloque) return;
    const campos = bloque.querySelectorAll(MARCABLES);
    if (campos.length !== 1) return;
    const campo = campos[0];
    if (!campo.hasAttribute("aria-invalid")) campo.setAttribute("aria-invalid", "true");
    // Conecta el campo con su mensaje, como hace Django con los campos que dibuja él.
    if (error.id && !campo.hasAttribute("aria-describedby")) {
      campo.setAttribute("aria-describedby", error.id);
    }
  }

  // El campo del error: el marcado como inválido en el mismo bloque.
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
    document.querySelectorAll(".error-campo").forEach(marcarCampo);
    const error = [...document.querySelectorAll(ERRORES)].find(visible);
    if (!error) return;
    const sinAnimacion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    error.scrollIntoView({ behavior: sinAnimacion ? "auto" : "smooth", block: "center" });
    const destino = campoDe(error) || error;
    if (destino === error) {
      // Un mensaje no recibe el cursor si no; y no lleva el borde de foco de los campos.
      if (!error.hasAttribute("tabindex")) error.setAttribute("tabindex", "-1");
      error.classList.add("outline-none");
    }
    destino.focus({ preventScroll: true });
  }

  // Se carga con "defer" después de Alpine: al llegar acá los pasos del asistente ya están
  // mostrados u ocultos. El cuadro siguiente asegura que la página ya esté dibujada.
  document.addEventListener("DOMContentLoaded", () => requestAnimationFrame(irAlPrimerError));
})();
