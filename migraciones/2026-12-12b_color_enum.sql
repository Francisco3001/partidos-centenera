-- color de equipos pasa de text con CHECK a un enum.
-- Para una base que ya existe. Correr una sola vez:
--   docker exec -i partidos-db psql -U futbol -d partidos -v ON_ERROR_STOP=1 < migraciones/2026-12-12b_color_enum.sql
BEGIN;
DROP VIEW equipos_jugadores, resultados, estadisticas_jugador;
CREATE TYPE color_equipo AS ENUM ('clara', 'oscura');
ALTER TABLE equipos DROP CONSTRAINT equipos_color_check,
                    ALTER COLUMN color TYPE color_equipo USING color::color_equipo;

-- Cada equipo con la lista de ids de sus jugadores
CREATE VIEW equipos_jugadores AS
SELECT e.id, e.partido_id, e.color, e.goles, e.pronostico_victoria,
       coalesce(array_agg(pa.jugador_id ORDER BY pa.jugador_id) FILTER (WHERE pa.id IS NOT NULL), '{}') AS jugadores
FROM equipos e
LEFT JOIN participaciones pa ON pa.equipo_id = e.id
GROUP BY e.id;

-- Resultado por partido: goles cargados vs. suma de goles de los jugadores
-- (pueden diferir por goles en contra)
CREATE VIEW resultados AS
SELECT p.id AS partido_id, p.fecha_hora, p.lugar, p.costo_cancha, p.video_url,
       e.id AS equipo_id, e.color, e.goles, e.pronostico_victoria,
       (SELECT coalesce(sum(goles),0) FROM participaciones pa WHERE pa.equipo_id = e.id) AS goles_de_jugadores,
       (SELECT count(*) FROM participaciones pa WHERE pa.equipo_id = e.id) AS jugadores
FROM partidos p JOIN equipos e ON e.partido_id = p.id;

-- Estadística por jugador por partido con promedio de ratings
CREATE VIEW estadisticas_jugador AS
SELECT pa.id AS participacion_id, pa.partido_id, pa.equipo_id, e.color,
       j.id AS jugador_id, j.nombre, pa.camiseta, pa.goles, pa.asistencias, pa.transporte,
       round(avg(r.puntaje), 2) AS rating_promedio,
       array_agg(r.puntaje ORDER BY r.id) FILTER (WHERE r.id IS NOT NULL) AS ratings
FROM participaciones pa
JOIN equipos e ON e.id = pa.equipo_id
JOIN jugadores j ON j.id = pa.jugador_id
LEFT JOIN ratings r ON r.participacion_id = pa.id
GROUP BY pa.id, e.id, j.id;

COMMIT;
