"""Pronóstico de un partido: % de ganar de cada equipo.

Sale del ratio de partidos ganados/perdidos de cada jugador:

1. Ratio de un jugador = (ganados + empatados/2 + 1) / (jugados + 2).
   El +1 / +2 hace que alguien sin partidos arranque en 0,5 (50 %) y que
   con pocos partidos no se vaya a 0 % o 100 % de golpe.
2. Fuerza de un equipo = suma del ratio de sus jugadores. Al sumar
   (y no promediar), un equipo con menos jugadores tiene menos chances:
   5 contra 4 parejos da 55,6 % a 44,4 %.
3. % de ganar = fuerza de cada equipo sobre la suma de las dos.
   Siempre suman 100. Sin jugadores en ninguno de los dos, 50 y 50.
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
    return sum(ratio(h) for h in equipo)


def pronosticar(clara: list[Historial], oscura: list[Historial]) -> tuple[float, float]:
    """Devuelve (% clara, % oscura), redondeados a 2 decimales y sumando 100."""
    fc, fo = fuerza(clara), fuerza(oscura)
    if fc + fo == 0:
        return 50.0, 50.0
    pc = round(100 * fc / (fc + fo), 2)
    return pc, round(100 - pc, 2)
