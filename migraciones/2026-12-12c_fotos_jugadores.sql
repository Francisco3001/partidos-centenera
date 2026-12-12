-- Fotos de los jugadores: una mini (para mostrar al lado del nombre) y una completa.
-- Para una base que ya existe. Correr una sola vez:
--   docker exec -i partidos-db psql -U futbol -d partidos -v ON_ERROR_STOP=1 < migraciones/2026-12-12c_fotos_jugadores.sql
ALTER TABLE jugadores
    ADD COLUMN foto_mini       bytea,
    ADD COLUMN foto_mini_tipo  text,
    ADD COLUMN foto            bytea,
    ADD COLUMN foto_tipo       text;
