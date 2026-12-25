/* Selector de recorte cuadrado para la miniatura de las fotos (la que se ve en el mapa).
 *
 * Se activa solo en los <input type="file"> con data-recorte="<id del campo oculto>". Al elegir
 * las fotos muestra cada una con un cuadrado que se mueve (arrastrándolo o con las flechas) y se
 * agranda o achica (con la barra o con + y -). En el campo oculto deja un recorte por foto,
 * separados por ";" y en el orden de las fotos: "x,y,lado", proporciones de la foto tal como se
 * ve ("x" y "lado" sobre el ancho, "y" sobre el alto). Lo lee apps/imagenes/recorte.py.
 * Sin JavaScript el campo queda vacío y la miniatura se recorta al centro.
 * El selector se dibuja después del campo, o dentro del elemento con id data-recorte-en.
 */
(function () {
  const PASO = 0.02; // lo que se mueve o cambia de tamaño con cada tecla (del lado menor)
  const MINIMO = 0.2; // el cuadrado más chico: 20 % del lado menor de la foto

  function crear(etiqueta, clases, atributos = {}) {
    const elemento = document.createElement(etiqueta);
    if (clases) elemento.className = clases;
    for (const [nombre, valor] of Object.entries(atributos)) {
      elemento.setAttribute(nombre, valor);
    }
    return elemento;
  }

  // Lee el tamaño real de la foto y arranca como el recorte automático: el cuadrado más
  // grande, centrado. Las medidas (l, t, s) van en píxeles de la foto original.
  function cargar(foto) {
    return new Promise((listo) => {
      const imagen = new Image();
      imagen.onload = () => {
        foto.ancho = imagen.naturalWidth;
        foto.alto = imagen.naturalHeight;
        const menor = Math.min(foto.ancho, foto.alto);
        foto.s = menor;
        foto.l = (foto.ancho - menor) / 2;
        foto.t = (foto.alto - menor) / 2;
        listo();
      };
      imagen.onerror = () => {
        foto.invalida = true;
        listo();
      };
      imagen.src = foto.url;
    });
  }

  function limitar(foto) {
    const menor = Math.min(foto.ancho, foto.alto);
    foto.s = Math.min(Math.max(foto.s, menor * MINIMO), menor);
    foto.l = Math.min(Math.max(foto.l, 0), foto.ancho - foto.s);
    foto.t = Math.min(Math.max(foto.t, 0), foto.alto - foto.s);
  }

  function comoTexto(foto) {
    if (foto.invalida) return "";
    return [foto.l / foto.ancho, foto.t / foto.alto, foto.s / foto.ancho]
      .map((numero) => numero.toFixed(4))
      .join(",");
  }

  function iniciar(entrada) {
    const oculto = document.getElementById(entrada.dataset.recorte);
    if (!oculto) return;
    oculto.value = ""; // si la página volvió con errores, las fotos se eligen de nuevo
    const caja = crear("div", "mt-3 space-y-3");
    caja.hidden = true;
    const lugar = entrada.dataset.recorteEn && document.getElementById(entrada.dataset.recorteEn);
    if (lugar) {
      lugar.append(caja);
    } else {
      entrada.after(caja);
    }

    let fotos = [];
    let actual = 0;
    let tanda = 0;
    let reposicionar = () => {};

    function guardar() {
      oculto.value = fotos.map(comoTexto).join(";");
    }

    function dibujar() {
      caja.replaceChildren();
      caja.hidden = false;
      const foto = fotos[actual];
      const numero = actual + 1;

      const ayuda = crear("p", "text-sm text-suave");
      ayuda.textContent =
        "Elegí qué parte de la foto se ve en el mapa: arrastrá el cuadrado y cambiá su " +
        "tamaño con la barra.";
      caja.append(ayuda);

      if (fotos.length > 1) {
        const tira = crear("div", "flex flex-wrap gap-2");
        fotos.forEach((otra, indice) => {
          const elegida = indice === actual;
          const boton = crear(
            "button",
            "size-14 overflow-hidden rounded border-2 " +
              (elegida ? "border-primario" : "border-borde"),
            {
              type: "button",
              "aria-pressed": String(elegida),
              "aria-label": `Ajustar la foto ${indice + 1}`,
            },
          );
          boton.append(crear("img", "size-full object-cover", { src: otra.url, alt: "" }));
          boton.addEventListener("click", () => {
            actual = indice;
            dibujar();
          });
          tira.append(boton);
        });
        caja.append(tira);
      }

      if (foto.invalida) {
        const aviso = crear("p", "text-sm text-suave");
        aviso.textContent = "No pudimos mostrar esta foto: su miniatura se va a recortar al centro.";
        caja.append(aviso);
        reposicionar = () => {};
        return;
      }

      const marco = crear("div", "relative inline-block max-w-full overflow-hidden rounded");
      const imagen = crear("img", "block max-h-[60vh] max-w-full select-none", {
        src: foto.url,
        alt: `Foto ${numero} elegida`,
        draggable: "false",
      });
      const cuadro = crear(
        "div",
        "absolute cursor-move border-2 border-white focus:outline-none " +
          "focus-visible:ring-4 focus-visible:ring-primario",
        {
          tabindex: "0",
          role: "group",
          "aria-label":
            `Recorte de la foto ${numero}. Movelo con las flechas y cambiá su tamaño ` +
            "con más y menos.",
        },
      );
      // Oscurece lo que queda afuera del cuadrado; el marco recorta la sombra.
      cuadro.style.boxShadow = "0 0 0 9999px rgb(0 0 0 / 0.5)";
      cuadro.style.touchAction = "none";
      marco.append(imagen, cuadro);
      caja.append(marco);

      const idBarra = `${oculto.id}-tamano`;
      const etiqueta = crear("label", "titulo-campo", { for: idBarra });
      etiqueta.textContent = "Tamaño del recorte";
      const barra = crear("input", "w-full", {
        type: "range",
        id: idBarra,
        min: String(MINIMO * 100),
        max: "100",
        step: "1",
      });
      const bloqueBarra = crear("div");
      bloqueBarra.append(etiqueta, barra);
      caja.append(bloqueBarra);

      const menor = Math.min(foto.ancho, foto.alto);

      reposicionar = () => {
        const escala = imagen.clientWidth / foto.ancho;
        if (!escala) return; // el paso del asistente está oculto
        cuadro.style.left = `${foto.l * escala}px`;
        cuadro.style.top = `${foto.t * escala}px`;
        cuadro.style.width = `${foto.s * escala}px`;
        cuadro.style.height = `${foto.s * escala}px`;
        barra.value = String(Math.round((foto.s / menor) * 100));
      };

      function actualizar() {
        limitar(foto);
        reposicionar();
        guardar();
      }

      // Cambia el tamaño sin mover el centro del cuadrado.
      function cambiarTamano(nuevo) {
        const centroX = foto.l + foto.s / 2;
        const centroY = foto.t + foto.s / 2;
        foto.s = nuevo;
        foto.l = centroX - foto.s / 2;
        foto.t = centroY - foto.s / 2;
        actualizar();
      }

      let inicio = null;
      cuadro.addEventListener("pointerdown", (evento) => {
        evento.preventDefault();
        cuadro.setPointerCapture(evento.pointerId);
        inicio = { x: evento.clientX, y: evento.clientY, l: foto.l, t: foto.t };
      });
      cuadro.addEventListener("pointermove", (evento) => {
        if (!inicio) return;
        const escala = imagen.clientWidth / foto.ancho;
        if (!escala) return;
        foto.l = inicio.l + (evento.clientX - inicio.x) / escala;
        foto.t = inicio.t + (evento.clientY - inicio.y) / escala;
        actualizar();
      });
      const soltar = () => {
        inicio = null;
      };
      cuadro.addEventListener("pointerup", soltar);
      cuadro.addEventListener("pointercancel", soltar);

      cuadro.addEventListener("keydown", (evento) => {
        const paso = menor * PASO;
        const movimientos = {
          ArrowLeft: [-paso, 0],
          ArrowRight: [paso, 0],
          ArrowUp: [0, -paso],
          ArrowDown: [0, paso],
        };
        if (movimientos[evento.key]) {
          const [dx, dy] = movimientos[evento.key];
          foto.l += dx;
          foto.t += dy;
          actualizar();
        } else if (evento.key === "+" || evento.key === "=") {
          cambiarTamano(foto.s + paso);
        } else if (evento.key === "-") {
          cambiarTamano(foto.s - paso);
        } else {
          return;
        }
        evento.preventDefault();
      });

      barra.addEventListener("input", () => cambiarTamano((Number(barra.value) / 100) * menor));

      imagen.addEventListener("load", reposicionar);
      if (imagen.complete) reposicionar();
    }

    entrada.addEventListener("change", () => {
      fotos.forEach((foto) => URL.revokeObjectURL(foto.url));
      fotos = Array.from(entrada.files).map((archivo) => ({ url: URL.createObjectURL(archivo) }));
      actual = 0;
      oculto.value = "";
      reposicionar = () => {};
      if (!fotos.length) {
        caja.replaceChildren();
        caja.hidden = true;
        return;
      }
      const esta = ++tanda; // si eligen otras fotos antes de que carguen, gana la última
      Promise.all(fotos.map(cargar)).then(() => {
        if (esta !== tanda) return;
        guardar();
        dibujar();
      });
    });

    window.addEventListener("resize", () => reposicionar());
  }

  document.querySelectorAll('input[type="file"][data-recorte]').forEach(iniciar);
})();
