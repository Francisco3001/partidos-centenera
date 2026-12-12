-- Esquema de partidos de fútbol

CREATE TABLE jugadores (
    id         serial PRIMARY KEY,
    nombre     text NOT NULL,
    apodo      text,
    foto_mini       bytea,   -- chiquita, para mostrar al lado del nombre
    foto_mini_tipo  text,    -- ej. image/jpeg
    foto            bytea,   -- completa (todavía no se usa)
    foto_tipo       text,
    creado_en  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE partidos (
    id            serial PRIMARY KEY,
    fecha_hora    timestamptz NOT NULL,
    lugar         text NOT NULL,
    costo_cancha  numeric(12,2) CHECK (costo_cancha >= 0),
    video_url     text,            -- puede no haber
    notas         text
);

CREATE TYPE color_equipo AS ENUM ('clara', 'oscura');

-- Dos equipos por partido: la clara y la oscura.
-- Los jugadores de cada equipo están en participaciones.equipo_id
-- (la vista equipos_jugadores muestra la lista de ids por equipo).
CREATE TABLE equipos (
    id                   serial PRIMARY KEY,
    partido_id           int  NOT NULL REFERENCES partidos(id) ON DELETE CASCADE,
    color                color_equipo NOT NULL,
    goles                int  CHECK (goles >= 0),               -- resultado oficial del equipo
    pronostico_victoria  numeric(5,2) CHECK (pronostico_victoria BETWEEN 0 AND 100), -- % calculado automáticamente
    UNIQUE (partido_id, color),
    UNIQUE (id, partido_id)
);

-- Un jugador en un partido: en qué equipo, camiseta, goles, asistencias, transporte
CREATE TABLE participaciones (
    id           serial PRIMARY KEY,
    partido_id   int  NOT NULL,
    equipo_id    int  NOT NULL,
    jugador_id   int  NOT NULL REFERENCES jugadores(id),
    camiseta     text,             -- número, color o la que sea
    goles        int  NOT NULL DEFAULT 0 CHECK (goles >= 0),
    asistencias  int  NOT NULL DEFAULT 0 CHECK (asistencias >= 0),
    transporte   text,             -- auto, bici, colectivo, a pie...
    FOREIGN KEY (equipo_id, partido_id) REFERENCES equipos(id, partido_id) ON DELETE CASCADE,
    UNIQUE (partido_id, jugador_id) -- nadie juega en los dos equipos
);

-- Varios ratings por jugador por partido
CREATE TABLE ratings (
    id                serial PRIMARY KEY,
    participacion_id  int NOT NULL REFERENCES participaciones(id) ON DELETE CASCADE,
    puntaje           numeric(3,1) NOT NULL CHECK (puntaje BETWEEN 0 AND 10),
    autor             text,        -- quién puso el rating (opcional)
    creado_en         timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON participaciones (jugador_id);
CREATE INDEX ON participaciones (equipo_id);
CREATE INDEX ON ratings (participacion_id);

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
