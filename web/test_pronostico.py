import unittest
from pronostico import Historial, pronosticar, ratio


class TestPronostico(unittest.TestCase):
    def test_sin_partidos_es_parejo(self):
        self.assertEqual(ratio(Historial()), 0.5)
        self.assertEqual(pronosticar([Historial()] * 5, [Historial()] * 5), (50.0, 50.0))

    def test_equipos_vacios(self):
        self.assertEqual(pronosticar([], []), (50.0, 50.0))

    def test_el_que_mas_gana_es_favorito(self):
        ganador, perdedor = Historial(ganados=4, jugados=4), Historial(jugados=4)
        pc, po = pronosticar([ganador] * 5, [perdedor] * 5)
        self.assertGreater(pc, po)
        self.assertEqual(pc + po, 100)
        self.assertEqual(pc, 83.33)  # 5/6 contra 1/6

    def test_empate_cuenta_medio(self):
        self.assertEqual(ratio(Historial(empatados=2, jugados=2)), 0.5)

    def test_menos_jugadores_menos_chances(self):
        self.assertEqual(pronosticar([Historial()] * 5, [Historial()] * 4), (55.56, 44.44))

    def test_equipo_sin_jugadores_no_gana(self):
        self.assertEqual(pronosticar([Historial()] * 3, []), (100.0, 0.0))

    def test_historial_imposible(self):
        with self.assertRaises(ValueError):
            ratio(Historial(ganados=3, jugados=2))


if __name__ == "__main__":
    unittest.main()
