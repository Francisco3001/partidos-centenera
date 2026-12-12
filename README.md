# Partidos Centenera

Registro de los partidos de fútbol del grupo: quién jugó, en qué equipo, cómo salió y cómo rindió cada uno.

En cada partido se arman dos equipos, la **Clara** y la **Oscura**. De cada partido se guarda la fecha, el lugar y el costo de la cancha. De cada jugador se guarda en qué equipo jugó, su camiseta, cómo llegó, sus goles, asistencias y ratings. Con eso se arman el historial de resultados y las estadísticas de cada jugador.

## Qué tiene

- **Base de datos** PostgreSQL con los partidos, equipos, jugadores y ratings.
- **Web** para usar todos los días:
  - ver los partidos y el detalle de cada uno,
  - armar un partido repartiendo a los jugadores entre Clara y Oscura, con un pronóstico automático del % de ganar de cada equipo,
  - cargar el resultado después del partido,
  - ver los totales de cada jugador.

## Cómo levantarlo

```bash
cp .env.example .env        # poné una contraseña propia
docker compose up -d --build
```

La web queda en http://localhost:8000.
