# Base de partidos (PostgreSQL)

```bash
cp .env.example .env        # cambiá la contraseña
docker compose up -d --build
docker exec -it partidos-db psql -U futbol -d partidos
```

El esquema (`init/01_schema.sql`) se crea solo la primera vez. Si lo cambiás, recreá el volumen: `docker compose down -v && docker compose up -d --build` (borra los datos).

## Tablas
- `jugadores`: nombre, apodo.
- `partidos`: fecha y hora, lugar, costo de la cancha, link al video (opcional).
- `equipos`: lado A/B de cada partido, nombre, goles (resultado) y pronóstico de victoria en %.
- `participaciones`: jugador en un partido: lado (A/B), camiseta, goles, asistencias, transporte.
- `ratings`: varios puntajes (0 a 10) por participación, con autor opcional.

Vistas: `resultados` (marcador, pronóstico, cantidad de jugadores y goles sumados de los jugadores) y `estadisticas_jugador` (lista de ratings y promedio).

## Reglas
- Un jugador no puede estar en los dos equipos del mismo partido.
- Borrar un partido borra sus equipos, participaciones y ratings.

## Ejemplo de carga
```sql
BEGIN;
INSERT INTO partidos (fecha_hora, lugar, costo_cancha, video_url)
VALUES ('2026-12-10 21:00-03', 'Cancha X', 48000, NULL) RETURNING id;   -- supongamos 1
INSERT INTO equipos (partido_id, lado, nombre, goles, pronostico_victoria)
VALUES (1, 'A', 'Blancos', 4, 55), (1, 'B', 'Negros', 3, 45);           
INSERT INTO participaciones (partido_id, lado, jugador_id, camiseta, goles, asistencias, transporte)
VALUES (1, 'A', 1, '10', 2, 1, 'bici'), ... ;
COMMIT;

INSERT INTO ratings (participacion_id, puntaje, autor) VALUES (1, 7.5, 'Juan'), (1, 8, 'Pedro');
```
