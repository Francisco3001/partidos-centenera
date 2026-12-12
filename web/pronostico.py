"""Pronóstico de un partido: % de ganar de cada equipo.

Sale del ratio de partidos ganados/perdidos de cada jugador:

1. Ratio de un jugador = (ganados + empatados/2 + 1) / (jugados + 2).
   El +1 / +2 hace que alguien sin partidos arranque en 0,5 (50 %) y que
   con pocos partidos no se vaya a 0 % o 100 % de golpe.
2. Fuerza de un equipo = promedio del ratio de sus jugadores
   (si no tiene jugadores, 0,5).
3. % de ganar = fuerza de cada equipo sobre la suma de las dos.
   Siempre suman 100.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Historial:
    ganados: int = 0
    empatados: int = 0
    jugados: int = 0


def ratio(h: Historial) -> float:
    perdidos = h.jugados - h.ganados - h.empatados
    if min(h.ganados, h.empatados, perdidos) < 0:
        raise ValueError(f"Historial imposible: {h}")
    return (h.ganados + h.empatados / 2 + 1) / (h.jugados + 2)


def fuerza(equipo: list[Historial]) -> float:
    if not equipo:
        return 0.5
    return sum(ratio(h) for h in equipo) / len(equipo)


def pronosticar(clara: list[Historial], oscura: list[Historial]) -> tuple[float, float]:
    """Devuelve (% clara, % oscura), redondeados a 2 decimales y sumando 100."""
    fc, fo = fuerza(clara), fuerza(oscura)
    pc = round(100 * fc / (fc + fo), 2)
    return pc, round(100 - pc, 2)
