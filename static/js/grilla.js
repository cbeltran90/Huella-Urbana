/* Mapa de las estadísticas: pinta cada sector según cuántas publicaciones tiene.
 *
 * Los sectores vienen en "grilla-celdas", con sus límites, su nivel (1 a 4) y el enlace a sus
 * fichas. La opacidad de cada nivel está en input.css (.grilla-nivel-N). La lista de abajo del
 * mapa tiene los mismos datos y se puede recorrer con el teclado.
 */
(function () {
  const leer = (id) => JSON.parse(document.getElementById(id).textContent);
  const config = leer("mapa-config");
  const celdas = leer("grilla-celdas").filter((celda) => celda.limites);
  const mapa = L.map("mapa-grilla").setView([-54.8019, -68.3030], 12);
  L.tileLayer(config.tiles_url, { maxZoom: 19, attribution: config.atribucion }).addTo(mapa);

  for (const celda of celdas) {
    const palabra = celda.total === 1 ? "publicación" : "publicaciones";
    L.rectangle(celda.limites, { className: `grilla-celda grilla-nivel-${celda.nivel}`, weight: 1 })
      .bindTooltip(`Sector ${celda.codigo}: ${celda.total} ${palabra}`)
      .on("click", () => window.location.assign(celda.url))
      .addTo(mapa);
  }
  if (celdas.length) {
    mapa.fitBounds(celdas.flatMap((celda) => celda.limites), { maxZoom: 14, padding: [20, 20] });
  }
})();
