import os
import psycopg
from psycopg.rows import dict_row
from pronostico import Historial, pronosticar
from flask import Flask, Response, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # fotos de hasta ~20 MB
TZ = "America/Argentina/Buenos_Aires"
EQUIPOS = {"clara": "Clara", "oscura": "Oscura"}


def db():
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        options=f"-c timezone={TZ}",
        row_factory=dict_row,
    )


def num(v, tipo=int):
    v = (v or "").strip()
    return tipo(v.replace(",", ".")) if v else None


TRANSPORTES = ["auto", "moto", "bici", "colectivo", "a pie"]


def fotos_mini():
    """id de jugador -> versión de su mini foto (para la URL), solo los que tienen."""
    with db() as c:
        return {r["id"]: r["v"] for r in c.execute(
            "SELECT id, left(md5(foto_mini), 8) AS v FROM jugadores WHERE foto_mini IS NOT NULL")}


@app.context_processor
def globales():
    return {"EQUIPOS": EQUIPOS, "TRANSPORTES": TRANSPORTES, "FOTOS": fotos_mini()}


@app.template_filter("fecha")
def fecha(d):
    dias = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    return f"{dias[d.weekday()]} {d.day} {meses[d.month - 1]} {d.year} · {d:%H:%M}"


@app.template_filter("plata")
def plata(v):
    return "$" + f"{v:,.0f}".replace(",", ".")


@app.get("/")
def partidos():
    with db() as c:
        filas = c.execute(
            "SELECT * FROM resultados ORDER BY fecha_hora DESC, partido_id, color"
        ).fetchall()
    lista = {}
    for f in filas:
        p = lista.setdefault(f["partido_id"], {**f, "equipos": {}})
        p["equipos"][f["color"]] = f
    return render_template("partidos.html", partidos=lista.values())


@app.get("/partido/<int:pid>")
def partido(pid):
    with db() as c:
        p = c.execute("SELECT * FROM partidos WHERE id = %s", (pid,)).fetchone()
        if not p:
            return "No existe ese partido", 404
        # Partidos viejos sin pronóstico: se calcula al abrirlos (si no tienen resultado)
        if c.execute("""SELECT 1 FROM equipos WHERE partido_id = %s
                        HAVING bool_and(goles IS NULL) AND bool_or(pronostico_victoria IS NULL)""",
                     (pid,)).fetchone():
            actualizar_pronostico(c, pid)
        equipos = {e["color"]: e for e in c.execute(
            "SELECT * FROM resultados WHERE partido_id = %s", (pid,))}
        jugadores = c.execute(
            "SELECT * FROM estadisticas_jugador WHERE partido_id = %s ORDER BY color, goles DESC, nombre",
            (pid,)).fetchall()
        nombres = nombres_jugadores(c)
    return render_template("partido.html", p=p, equipos=equipos, jugadores=jugadores, nombres=nombres)


# Una fila por jugador por partido con resultado cargado
JUGADO = """
    SELECT pa.jugador_id, pa.goles, pa.asistencias,
           e.goles > r.goles AS gano, e.goles = r.goles AS empato
    FROM participaciones pa
    JOIN equipos e ON e.id = pa.equipo_id
    JOIN equipos r ON r.partido_id = e.partido_id AND r.id <> e.id
    WHERE e.goles IS NOT NULL AND r.goles IS NOT NULL"""


def historiales(c):
    """id de jugador -> Historial (ganados, empatados, jugados)."""
    return {r["jugador_id"]: Historial(r["g"], r["e"], r["j"]) for r in c.execute(f"""
        SELECT jugador_id, count(*) FILTER (WHERE gano) AS g,
               count(*) FILTER (WHERE empato) AS e, count(*) AS j
        FROM ({JUGADO}) x GROUP BY jugador_id""")}


def actualizar_pronostico(c, pid):
    """Recalcula el % de cada equipo mientras el partido no tenga resultado."""
    equipos = c.execute("SELECT id, color, goles FROM equipos WHERE partido_id = %s", (pid,)).fetchall()
    if any(e["goles"] is not None for e in equipos):
        return
    hist = historiales(c)
    por_color = {color: [] for color in EQUIPOS}
    for r in c.execute("""SELECT e.color, pa.jugador_id FROM participaciones pa
                          JOIN equipos e ON e.id = pa.equipo_id WHERE pa.partido_id = %s""", (pid,)):
        por_color[r["color"]].append(hist.get(r["jugador_id"], Historial()))
    pc, po = pronosticar(por_color["clara"], por_color["oscura"])
    for color, pct in (("clara", pc), ("oscura", po)):
        c.execute("UPDATE equipos SET pronostico_victoria = %s WHERE partido_id = %s AND color = %s",
                  (pct, pid, color))


@app.post("/pronostico")
def pronostico_en_vivo():
    """Para el armado de equipos: recibe {clara: [nombres], oscura: [nombres]}."""
    datos = request.get_json(silent=True) or {}
    with db() as c:
        ids, hist = {n.lower(): i for n, i in ids_por_nombre(c).items()}, historiales(c)
    equipo = lambda color: [hist.get(ids.get(n.lower()), Historial()) for n in datos.get(color, [])]
    pc, po = pronosticar(equipo("clara"), equipo("oscura"))
    return {"clara": pc, "oscura": po}


@app.get("/jugadores")
def jugadores():
    with db() as c:
        filas = c.execute("""
            WITH jugado AS (""" + JUGADO + """)
            SELECT j.id, j.nombre, j.apodo,
                   count(x.jugador_id) AS jugados,
                   count(*) FILTER (WHERE x.gano) AS ganados,
                   coalesce(sum(x.goles), 0) AS goles,
                   coalesce(sum(x.asistencias), 0) AS asistencias,
                   (SELECT round(avg(r.puntaje), 2) FROM ratings r
                      JOIN participaciones p ON p.id = r.participacion_id
                     WHERE p.jugador_id = j.id) AS rating
            FROM jugadores j LEFT JOIN jugado x ON x.jugador_id = j.id
            GROUP BY j.id
            ORDER BY ganados DESC, goles DESC, j.nombre""").fetchall()
    return render_template("jugadores.html", jugadores=filas)


@app.post("/jugadores")
def agregar_jugador():
    nombre = request.form.get("nombre", "").strip()
    if nombre:
        with db() as c:
            c.execute("INSERT INTO jugadores (nombre, apodo) VALUES (%s, %s)",
                      (nombre, request.form.get("apodo", "").strip() or None))
    return redirect(url_for("jugadores"))


def leer_imagen(campo):
    """Devuelve (bytes, tipo) si se subió una imagen en ese campo, si no None."""
    archivo = request.files.get(campo)
    if not archivo or not archivo.filename:
        return None
    if not (archivo.mimetype or "").startswith("image/"):
        raise ValueError("El archivo tiene que ser una imagen.")
    return archivo.read(), archivo.mimetype


@app.route("/jugadores/<int:jid>/editar", methods=["GET", "POST"])
def editar_jugador(jid):
    with db() as c:
        j = c.execute("""SELECT id, nombre, apodo, foto_mini IS NOT NULL AS tiene_mini,
                                foto IS NOT NULL AS tiene_foto,
                                (SELECT count(*) FROM participaciones WHERE jugador_id = j.id) AS partidos
                         FROM jugadores j WHERE id = %s""", (jid,)).fetchone()
    if not j:
        return "No existe ese jugador", 404
    if request.method == "GET":
        return render_template("editar_jugador.html", j=j)

    f = request.form
    nombre = f.get("nombre", "").strip()
    if not nombre:
        flash("El nombre no puede quedar vacío.")
        return redirect(url_for("editar_jugador", jid=jid))
    try:
        mini, foto = leer_imagen("foto_mini"), leer_imagen("foto")
        with db() as c, c.transaction():
            c.execute("UPDATE jugadores SET nombre = %s, apodo = %s WHERE id = %s",
                      (nombre, f.get("apodo", "").strip() or None, jid))
            if mini:
                c.execute("UPDATE jugadores SET foto_mini = %s, foto_mini_tipo = %s WHERE id = %s", (*mini, jid))
            if foto:
                c.execute("UPDATE jugadores SET foto = %s, foto_tipo = %s WHERE id = %s", (*foto, jid))
    except (psycopg.Error, ValueError) as e:
        flash(f"Error: {e}")
        return redirect(url_for("editar_jugador", jid=jid))
    return redirect(url_for("jugadores"))


@app.post("/jugadores/<int:jid>/quitar/<any(foto_mini, foto):cual>")
def quitar_foto(jid, cual):
    with db() as c:
        c.execute(f"UPDATE jugadores SET {cual} = NULL, {cual}_tipo = NULL WHERE id = %s", (jid,))
    return redirect(url_for("editar_jugador", jid=jid))


@app.post("/jugadores/<int:jid>/borrar")
def borrar_jugador(jid):
    # Lo saca también de los partidos en los que jugó (y sus ratings)
    with db() as c, c.transaction():
        partidos = [r["partido_id"] for r in c.execute(
            "DELETE FROM participaciones WHERE jugador_id = %s RETURNING partido_id", (jid,))]
        c.execute("DELETE FROM jugadores WHERE id = %s", (jid,))
        for pid in partidos:
            actualizar_pronostico(c, pid)
    return redirect(url_for("jugadores"))


@app.get("/jugadores/<int:jid>/<any(foto_mini, foto):cual>")
def foto_jugador(jid, cual):
    with db() as c:
        row = c.execute(f"SELECT {cual} AS datos, {cual}_tipo AS tipo FROM jugadores WHERE id = %s",
                        (jid,)).fetchone()
    if not row or row["datos"] is None:
        return "Sin foto", 404
    resp = Response(bytes(row["datos"]), mimetype=row["tipo"] or "image/jpeg")
    # Con ?v=<hash> la URL cambia cuando cambia la foto, así que se puede cachear para siempre
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable" if request.args.get("v") else "no-cache"
    return resp


def error_msg(e):
    if isinstance(e, psycopg.errors.UniqueViolation):
        return "Un jugador está cargado dos veces en el mismo partido."
    return f"Error: {e}"


def nombres_jugadores(c):
    return [r["nombre"] for r in c.execute("SELECT nombre FROM jugadores ORDER BY nombre")]


def ids_por_nombre(c):
    return {r["nombre"]: r["id"] for r in c.execute("SELECT id, nombre FROM jugadores")}


def jugador_id(c, nombre):
    row = c.execute("SELECT id FROM jugadores WHERE lower(nombre) = lower(%s) ORDER BY id LIMIT 1",
                    (nombre,)).fetchone()
    return row["id"] if row else c.execute(
        "INSERT INTO jugadores (nombre) VALUES (%s) RETURNING id", (nombre,)).fetchone()["id"]


def agregar_participacion(c, pid, nombre, color, camiseta, transporte):
    equipo = c.execute("SELECT id FROM equipos WHERE partido_id = %s AND color = %s",
                       (pid, color if color in EQUIPOS else "clara")).fetchone()
    c.execute(
        """INSERT INTO participaciones (partido_id, equipo_id, jugador_id, camiseta, transporte)
           VALUES (%s,%s,%s,%s,%s)""",
        (pid, equipo["id"], jugador_id(c, nombre),
         (camiseta or "").strip() or None, (transporte or "").strip() or None))


# Paso 1: armar el partido (sin resultado)
def seleccion_del_form(f):
    """Jugadores elegidos en el armado: listas paralelas nombre/color/camiseta/transporte."""
    filas = zip(f.getlist("nombre"), f.getlist("color"), f.getlist("camiseta"), f.getlist("transporte"))
    return [dict(nombre=n.strip(), color=l, camiseta=c, transporte=t) for n, l, c, t in filas if n.strip()]


@app.route("/partidos/nuevo", methods=["GET", "POST"])
def nuevo_partido():
    with db() as c:
        nombres, ids = nombres_jugadores(c), ids_por_nombre(c)
    if request.method == "GET":
        return render_template("nuevo.html", nombres=nombres, ids=ids, f={}, seleccion=[])

    f = request.form
    seleccion = seleccion_del_form(f)
    try:
        with db() as c, c.transaction():
            pid = c.execute(
                f"""INSERT INTO partidos (fecha_hora, lugar, costo_cancha, notas)
                    VALUES (%s::timestamp AT TIME ZONE '{TZ}', %s, %s, %s) RETURNING id""",
                (f["fecha_hora"], f["lugar"].strip(), num(f.get("costo"), float),
                 f.get("notas", "").strip() or None),
            ).fetchone()["id"]
            # Siempre Clara contra Oscura; el pronóstico se calcula con pronostico.py
            for color in EQUIPOS:
                c.execute("INSERT INTO equipos (partido_id, color) VALUES (%s,%s)", (pid, color))
            for j in seleccion:
                agregar_participacion(c, pid, j["nombre"], j["color"], j["camiseta"], j["transporte"])
            actualizar_pronostico(c, pid)
    except (psycopg.Error, ValueError) as e:
        flash(error_msg(e))
        return render_template("nuevo.html", nombres=nombres, ids=ids, f=f, seleccion=seleccion), 400
    return redirect(url_for("partido", pid=pid))


@app.route("/partido/<int:pid>/editar", methods=["GET", "POST"])
def editar_partido(pid):
    with db() as c:
        p = c.execute("SELECT * FROM partidos WHERE id = %s", (pid,)).fetchone()
        if not p:
            return "No existe ese partido", 404
        nombres, ids = nombres_jugadores(c), ids_por_nombre(c)
        actuales = c.execute(
            """SELECT j.nombre, e.color, pa.camiseta, pa.transporte
               FROM participaciones pa JOIN jugadores j ON j.id = pa.jugador_id
               JOIN equipos e ON e.id = pa.equipo_id
               WHERE pa.partido_id = %s ORDER BY pa.id""", (pid,)).fetchall()
    ctx = dict(nombres=nombres, ids=ids, p=p, editando=True)
    if request.method == "GET":
        f = {"fecha_hora": f"{p['fecha_hora']:%Y-%m-%dT%H:%M}", "lugar": p["lugar"],
             "costo": "" if p["costo_cancha"] is None else f"{p['costo_cancha']:.0f}",
             "notas": p["notas"] or "", "video_url": p["video_url"] or ""}
        seleccion = [{k: v or "" for k, v in a.items()} for a in actuales]
        return render_template("nuevo.html", f=f, seleccion=seleccion, **ctx)

    f = request.form
    seleccion = seleccion_del_form(f)
    try:
        with db() as c, c.transaction():
            c.execute(
                f"""UPDATE partidos SET fecha_hora = %s::timestamp AT TIME ZONE '{TZ}', lugar = %s,
                        costo_cancha = %s, notas = %s, video_url = %s WHERE id = %s""",
                (f["fecha_hora"], f["lugar"].strip(), num(f.get("costo"), float),
                 f.get("notas", "").strip() or None, f.get("video_url", "").strip() or None, pid))
            equipo_de = {r["color"]: r["id"] for r in c.execute(
                "SELECT id, color FROM equipos WHERE partido_id = %s", (pid,))}
            quedan = []
            for j in seleccion:
                jid = jugador_id(c, j["nombre"])
                quedan.append(jid)
                # Si ya estaba, se actualiza (conserva goles, asistencias y ratings)
                c.execute(
                    """INSERT INTO participaciones (partido_id, equipo_id, jugador_id, camiseta, transporte)
                       VALUES (%s,%s,%s,%s,%s)
                       ON CONFLICT (partido_id, jugador_id) DO UPDATE
                       SET equipo_id = EXCLUDED.equipo_id, camiseta = EXCLUDED.camiseta,
                           transporte = EXCLUDED.transporte""",
                    (pid, equipo_de[j["color"] if j["color"] in EQUIPOS else "clara"], jid,
                     (j["camiseta"] or "").strip() or None, (j["transporte"] or "").strip() or None))
            c.execute("DELETE FROM participaciones WHERE partido_id = %s AND NOT (jugador_id = ANY(%s))",
                      (pid, quedan))
            actualizar_pronostico(c, pid)
    except (psycopg.Error, ValueError) as e:
        flash(error_msg(e))
        return render_template("nuevo.html", f=f, seleccion=seleccion, **ctx), 400
    return redirect(url_for("partido", pid=pid))


@app.post("/partido/<int:pid>/borrar")
def borrar_partido(pid):
    with db() as c:
        c.execute("DELETE FROM partidos WHERE id = %s", (pid,))   # se lleva equipos, participaciones y ratings
    return redirect(url_for("partidos"))


# Sumar un jugador a un partido ya creado
@app.post("/partido/<int:pid>/jugadores")
def sumar_jugador(pid):
    f = request.form
    nombre = f.get("nombre", "").strip()
    if nombre:
        try:
            with db() as c, c.transaction():
                agregar_participacion(c, pid, nombre, f.get("color"), f.get("camiseta"), f.get("transporte"))
                actualizar_pronostico(c, pid)
        except psycopg.Error as e:
            flash(error_msg(e))
    return redirect(url_for("partido", pid=pid))


@app.post("/participacion/<int:paid>/quitar")
def quitar_jugador(paid):
    with db() as c, c.transaction():
        row = c.execute("DELETE FROM participaciones WHERE id = %s RETURNING partido_id", (paid,)).fetchone()
        if row:
            actualizar_pronostico(c, row["partido_id"])
    return redirect(url_for("partido", pid=row["partido_id"]) if row else url_for("partidos"))


# Paso 2: cargar el resultado
@app.route("/partido/<int:pid>/resultado", methods=["GET", "POST"])
def resultado(pid):
    with db() as c:
        p = c.execute("SELECT * FROM partidos WHERE id = %s", (pid,)).fetchone()
        if not p:
            return "No existe ese partido", 404
        equipos = {e["color"]: e for e in c.execute("SELECT * FROM equipos WHERE partido_id = %s", (pid,))}
        jugadores = c.execute(
            """SELECT pa.id, e.color, pa.goles, pa.asistencias, j.nombre
               FROM participaciones pa JOIN jugadores j ON j.id = pa.jugador_id
               JOIN equipos e ON e.id = pa.equipo_id
               WHERE pa.partido_id = %s ORDER BY e.color, j.nombre""", (pid,)).fetchall()
    if request.method == "GET":
        return render_template("resultado.html", p=p, equipos=equipos, jugadores=jugadores)

    f = request.form
    try:
        with db() as c, c.transaction():
            for color in EQUIPOS:
                c.execute("UPDATE equipos SET goles = %s WHERE partido_id = %s AND color = %s",
                          (num(f.get(f"goles_{color}")), pid, color))
            for j in jugadores:
                c.execute("UPDATE participaciones SET goles = %s, asistencias = %s WHERE id = %s",
                          (num(f.get(f"g{j['id']}")) or 0, num(f.get(f"a{j['id']}")) or 0, j["id"]))
            c.execute("UPDATE partidos SET video_url = %s WHERE id = %s",
                      (f.get("video_url", "").strip() or None, pid))
    except (psycopg.Error, ValueError) as e:
        flash(error_msg(e))
        return redirect(url_for("resultado", pid=pid))
    return redirect(url_for("partido", pid=pid))
