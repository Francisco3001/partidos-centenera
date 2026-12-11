-- Esquema de partidos de fútbol

CREATE TABLE jugadores (
    id         serial PRIMARY KEY,
    nombre     text NOT NULL,
    apodo      text,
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

-- Dos equipos por partido (lado A y B)
CREATE TABLE equipos (
    id                   serial PRIMARY KEY,
    partido_id           int  NOT NULL REFERENCES partidos(id) ON DELETE CASCADE,
    lado                 char(1) NOT NULL CHECK (lado IN ('A','B')),
    nombre               text,     -- ej. "Blancos", "Pecheras"
    goles                int  CHECK (goles >= 0),               -- resultado oficial del equipo
    pronostico_victoria  numeric(5,2) CHECK (pronostico_victoria BETWEEN 0 AND 100), -- % estimado antes del partido
    UNIQUE (partido_id, lado)
);

-- Un jugador en un partido: en qué equipo, camiseta, goles, asistencias, transporte
CREATE TABLE participaciones (
    id           serial PRIMARY KEY,
    partido_id   int  NOT NULL,
    lado         char(1) NOT NULL, -- A o B: en qué equipo jugó
    jugador_id   int  NOT NULL REFERENCES jugadores(id),
    camiseta     text,             -- número, color o la que sea
    goles        int  NOT NULL DEFAULT 0 CHECK (goles >= 0),
    asistencias  int  NOT NULL DEFAULT 0 CHECK (asistencias >= 0),
    transporte   text,             -- auto, bici, colectivo, a pie...
    FOREIGN KEY (partido_id, lado) REFERENCES equipos(partido_id, lado) ON DELETE CASCADE,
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
CREATE INDEX ON ratings (participacion_id);

-- Resultado por partido: goles cargados vs. suma de goles de los jugadores
-- (pueden diferir por goles en contra)
CREATE VIEW resultados AS
SELECT p.id AS partido_id, p.fecha_hora, p.lugar, p.costo_cancha, p.video_url,
       e.lado, e.nombre AS equipo, e.goles, e.pronostico_victoria,
       (SELECT coalesce(sum(goles),0) FROM participaciones pa WHERE pa.partido_id = e.partido_id AND pa.lado = e.lado) AS goles_de_jugadores,
       (SELECT count(*) FROM participaciones pa WHERE pa.partido_id = e.partido_id AND pa.lado = e.lado) AS jugadores
FROM partidos p JOIN equipos e ON e.partido_id = p.id;

-- Estadística por jugador por partido con promedio de ratings
CREATE VIEW estadisticas_jugador AS
SELECT pa.partido_id, j.id AS jugador_id, j.nombre, pa.lado, pa.camiseta,
       pa.goles, pa.asistencias, pa.transporte,
       round(avg(r.puntaje), 2) AS rating_promedio,
       array_agg(r.puntaje ORDER BY r.id) FILTER (WHERE r.id IS NOT NULL) AS ratings
FROM participaciones pa
JOIN jugadores j ON j.id = pa.jugador_id
LEFT JOIN ratings r ON r.participacion_id = pa.id
GROUP BY pa.id, j.id;
