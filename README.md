# Huella Urbana


Plataforma comunitaria geolocalizada. Stack: Django 5.2 LTS + PostGIS + HTMX + Alpine.js + Leaflet.


## Arranque rápido (desarrollo)


```bash
cp .env.example .env
docker compose up --build
```


La app queda en http://localhost:8080


## Flujo de trabajo


- `main` está protegida: no se pushea directo.
- Una rama por tarea: `feat/<tema>`, `fix/<tema>`, `chore/<tema>`.
- Pull Request chico, con al menos una aprobación de otra persona.
- Commits en formato Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`).
- Antes de pushear: `pre-commit run --all-files`.

## Datos de demostración

Para cargar todas las cuentas y los recorridos de la demo (tránsito, adopción, extravío, estadísticas, contenidos y mapa):

    docker compose exec web python manage.py cargar_demo

Se puede correr las veces que haga falta sin duplicar datos. La contraseña de todas las cuentas demo es `demo-huella-2026` (se cambia con `--password`) y se entra con el correo, por ejemplo `moderador@demo.huella.test`, `zoonosis@demo.huella.test` o `refugio@demo.huella.test`. Para Nina y Pipo se pueden pasar fotos propias con `--foto-nina` y `--foto-pipo`.

## Notificaciones push

Los avisos push necesitan un par de claves VAPID en el `.env`. Para generarlas:

```bash
docker compose exec web python -c "from py_vapid import Vapid01, b64urlencode; from cryptography.hazmat.primitives import serialization as s; v = Vapid01(); v.generate_keys(); print('VAPID_PUBLIC_KEY=' + b64urlencode(v.public_key.public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint))); print('VAPID_PRIVATE_KEY=' + b64urlencode(v.private_key.private_numbers().private_value.to_bytes(32, 'big')))"
```

Copiá las dos líneas que muestra al `.env` (no al `.env.example`) y recreá el contenedor para que las lea: `docker compose up -d web` (`restart` no alcanza). La clave privada firma los avisos: no la compartas ni la subas a git. Cada entorno usa claves propias; si se cambian, los dispositivos tienen que volver a activar los avisos.

Para probar:

- Solo funciona en `http://localhost:8080` o con HTTPS; desde otra máquina por IP no.
- Usá una ventana normal: en incógnito el navegador bloquea las notificaciones.
- En Brave hay que activar `brave://settings/privacy` → «Usar los servicios de Google para mensajería push».
- En iPhone o iPad hay que agregar el sitio a la pantalla de inicio y abrirlo desde ahí.

Cada persona activa los avisos de su dispositivo en Mi perfil → Notificaciones en el dispositivo.

## Tareas programadas

El servicio `cron` de Docker Compose ejecuta `python manage.py tareas_programadas`: una vez por minuto corre las tareas de cada minuto y, una vez por día, entre las 03:00 y las 03:29 (hora de Ushuaia), las diarias. Se levanta solo con `docker compose up -d`.

Las tareas están en `apps/core/tareas.py`, en dos listas: `CADA_MINUTO` y `DIARIAS`. Para sumar una, agregá el nombre del comando de Django a la lista que corresponda. Cada comando tiene que poder correrse más de una vez sin duplicar nada: si el contenedor se reinicia, una tarea puede repetirse, y si está apagado a la hora de las diarias, ese día no corren (al siguiente tienen que ponerse al día solas).

Comandos útiles:

```bash
docker compose logs -f cron                                            # ver qué corrió
docker compose exec web python manage.py tareas_programadas --una-vez  # un ciclo a mano
docker compose exec web python manage.py tareas_programadas --una-vez --diarias  # con las diarias
docker compose restart cron                                            # tomar cambios de código
docker compose stop cron                                               # frenarlo un rato
```

En desarrollo el servicio usa el código montado, pero no se recarga solo: después de cambiar una tarea, `docker compose restart cron`. Si una tarea falla, queda en el log y las demás siguen.
