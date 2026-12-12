# Base de partidos (PostgreSQL)

```bash
cp .env.example .env        # cambiá la contraseña
docker compose up -d --build
docker exec -it partidos-db psql -U futbol -d partidos
```

## Interfaz web
`docker compose up -d --build` también levanta la web (`web/`, Flask) en http://localhost:8000:
ver partidos, detalle de cada partido y jugadores con totales. Solo escucha en la propia compu.

La carga va en dos pasos:
1. **+ Nuevo partido**: fecha, lugar, cancha, jugadores de la Clara y de la Oscura (camiseta, transporte). Si un nombre no existe, lo crea.
   Después se pueden sumar o sacar jugadores desde la página del partido.
2. **Cargar resultado** (en la página del partido): goles de cada equipo, goles y asistencias de cada jugador y link al video.

El esquema (`init/01_schema.sql`) se crea solo la primera vez. Para una base que ya tiene datos, los cambios de esquema están en `migraciones/` (se corren una vez, en orden). Si lo cambiás, recreá el volumen: `docker compose down -v && docker compose up -d --build` (borra los datos).

## Tablas
- `jugadores`: nombre, apodo.
- `partidos`: fecha y hora, lugar, costo de la cancha, link al video (opcional).
- `equipos`: id, partido al que pertenece, color (enum `color_equipo`: `clara` u `oscura`), goles (resultado) y pronóstico de victoria en % (se calcula automáticamente).
- `participaciones`: jugador en un equipo de un partido: camiseta, goles, asistencias, transporte. Es lo que arma la lista de jugadores de cada equipo.
- `ratings`: varios puntajes (0 a 10) por participación, con autor opcional.

Vistas: `equipos_jugadores` (cada equipo con la lista de ids de sus jugadores), `resultados` (marcador, pronóstico, cantidad de jugadores y goles sumados de los jugadores) y `estadisticas_jugador` (lista de ratings y promedio).

## Reglas
- Un jugador no puede estar en los dos equipos del mismo partido.
- Borrar un partido borra sus equipos, participaciones y ratings.

## Ejemplo de carga
```sql
BEGIN;
INSERT INTO partidos (fecha_hora, lugar, costo_cancha)
VALUES ('2026-12-10 21:00-03', 'Cancha X', 48000) RETURNING id;          -- supongamos 1
INSERT INTO equipos (partido_id, color) VALUES (1, 'clara'), (1, 'oscura') RETURNING id;  -- supongamos 1 y 2
INSERT INTO participaciones (partido_id, equipo_id, jugador_id, camiseta, transporte)
VALUES (1, 1, 1, '10', 'bici'), (1, 2, 2, NULL, 'auto');
COMMIT;

-- Resultado
UPDATE equipos SET goles = 4 WHERE id = 1;
UPDATE participaciones SET goles = 2, asistencias = 1 WHERE id = 1;
INSERT INTO ratings (participacion_id, puntaje, autor) VALUES (1, 7.5, 'Juan');

SELECT * FROM equipos_jugadores WHERE partido_id = 1;   -- {1} y {2}
```
