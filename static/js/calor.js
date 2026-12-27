/* Mapa de calor del mapa interactivo (CU-21). Va con la capa de animales peligrosos.
 *
 * Pide los datos recién cuando se tilda esa capa y los vuelve a pedir al cambiar el período. El
 * período afecta solo al calor, no a los marcadores. Necesita en la página el bloque "calor" de
 * mapa.html.
 */
(function () {
  // De menos a más avistamientos. La referencia de la pantalla usa los mismos colores.
  const COLORES = [
    [0.3, "#fde047"],
    [0.65, "#f97316"],
    [1, "#991b1b"],
  ];
  const OPCIONES = {
    radius: 22,
    blur: 18,
    maxZoom: 13,
    minOpacity: 0.3,
    gradient: Object.fromEntries(COLORES),
  };
  // Lado de las zonas, en grados: lo que la capa junta en una misma mancha (unos 300 metros).
  const ZONA = { latitud: 0.0027, longitud: 0.0047 };

  // La zona con más avistamientos marca el tope de la gama. Las manchas vecinas se superponen y
  // se suman: el doble deja margen para que se distinga una zona de otra.
  function tope(puntos) {
    const zonas = {};
    for (const [latitud, longitud, total] of puntos) {
      const zona = `${Math.floor(latitud / ZONA.latitud)},${Math.floor(longitud / ZONA.longitud)}`;
      zonas[zona] = (zonas[zona] || 0) + total;
    }
    return Math.max(...Object.values(zonas)) * 2;
  }

  function iniciar(mapa, url) {
    const casilla = document.querySelector('input[name="capa"][value="peligrosos"]');
    const opciones = document.getElementById("calor-opciones");
    const formulario = document.getElementById("calor-periodo");
    const fechas = document.getElementById("calor-fechas");
    const estado = document.getElementById("calor-estado");
    const error = document.getElementById("calor-error");
    let capa = null;
    let pedido = 0;

    document.getElementById("calor-referencia").style.background =
      `linear-gradient(to right, ${COLORES.map(([, color]) => color).join(", ")})`;

    function quitar() {
      if (capa) mapa.removeLayer(capa);
      capa = null;
    }

    function dibujar(datos) {
      quitar();
      const palabra = datos.total === 1 ? "avistamiento" : "avistamientos";
      estado.textContent = datos.total
        ? `${datos.total} ${palabra} en el período.`
        : "No hubo avistamientos en ese período.";
      if (!datos.total) return;
      capa = L.heatLayer(datos.puntos, { ...OPCIONES, max: tope(datos.puntos) }).addTo(mapa);
    }

    async function actualizar() {
      const numero = ++pedido;
      error.hidden = true;
      let mensaje = "No pudimos cargar el mapa de calor. Probá de nuevo.";
      try {
        const respuesta = await fetch(`${url}?${new URLSearchParams(new FormData(formulario))}`);
        const datos = await respuesta.json();
        // Si mientras tanto se pidió otro período o se apagó la capa, esta respuesta no va.
        if (numero !== pedido) return;
        if (respuesta.ok) {
          dibujar(datos);
          return;
        }
        mensaje = datos.error || mensaje;
      } catch {
        if (numero !== pedido) return;
      }
      quitar();
      estado.textContent = "";
      error.textContent = mensaje;
      error.hidden = false;
    }

    casilla.addEventListener("change", () => {
      opciones.hidden = !casilla.checked;
      if (casilla.checked) {
        actualizar();
      } else {
        pedido += 1;
        quitar();
      }
    });
    formulario.addEventListener("submit", (evento) => {
      evento.preventDefault();
      actualizar();
    });
    formulario.elements.periodo.addEventListener("change", (evento) => {
      const esRango = evento.target.value === "rango";
      fechas.hidden = !esRango;
      // Con un rango se espera a que toque «Ver», cuando ya cargó las dos fechas.
      if (!esRango) actualizar();
    });
  }

  window.Calor = { iniciar: iniciar };
})();
