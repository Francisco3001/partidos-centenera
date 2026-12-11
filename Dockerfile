FROM postgres:17
# Los .sql de esta carpeta corren solos la primera vez que se crea el volumen
COPY init/ /docker-entrypoint-initdb.d/
