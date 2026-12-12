-- Equipos: id propio, color (clara/oscura) y partido.
-- Los jugadores de cada equipo se cuelgan de participaciones.equipo_id
-- (la vista equipos_jugadores muestra la lista de ids).
-- Para una base que ya existe. Correr una sola vez:
--   docker exec -i partidos-db psql -U futbol -d partidos -v ON_ERROR_STOP=1 < migraciones/2026-12-12_equipos_color.sql
BEGIN;
DROP VIEW resultados, estadisticas_jugador;

ALTER TABLE equipos ADD COLUMN color text;
UPDATE equipos SET color = CASE lado WHEN 'A' THEN 'clara' ELSE 'oscura' END;
ALTER TABLE equipos ALTER COLUMN color SET NOT NULL,
                    ADD CHECK (color IN ('clara', 'oscura')),
                    ADD UNIQUE (partido_id, color),
                    ADD UNIQUE (id, partido_id);

ALTER TABLE participaciones ADD COLUMN equipo_id int;
UPDATE participaciones pa SET equipo_id = e.id
FROM equipos e WHERE e.partido_id = pa.partido_id AND e.lado = pa.lado;
ALTER TABLE participaciones ALTER COLUMN equipo_id SET NOT NULL,
                            DROP CONSTRAINT participaciones_partido_id_lado_fkey,
                            ADD FOREIGN KEY (equipo_id, partido_id) REFERENCES equipos (id, partido_id) ON DELETE CASCADE,
                            DROP COLUMN lado;
CREATE INDEX ON participaciones (equipo_id);

ALTER TABLE equipos DROP COLUMN lado, DROP COLUMN nombre;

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
