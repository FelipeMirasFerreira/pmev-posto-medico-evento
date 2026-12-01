"""Testes dos algoritmos de ordenacao: corretude, estabilidade e custo."""

import random
import unittest

from app.algoritmos import ALGORITMOS, ordenar


class TestOrdenacao(unittest.TestCase):
    def setUp(self):
        gerador = random.Random(1)
        self.casos = [[], [5], [2, 1], [3, 3, 3],
                      [gerador.randint(-50, 50) for _ in range(300)],
                      list(range(100)), list(range(100, 0, -1))]

    def test_corretude_contra_referencia(self):
        # sorted() aparece SOMENTE no teste, como gabarito
        for nome in ALGORITMOS:
            for caso in self.casos:
                resultado, _ = ordenar(caso, nome)
                self.assertEqual(resultado, sorted(caso), nome)
                desc, _ = ordenar(caso, nome, decrescente=True)
                self.assertEqual(desc, sorted(caso, reverse=True), nome)

    def test_nao_altera_original(self):
        original = [3, 1, 2]
        for nome in ALGORITMOS:
            ordenar(original, nome)
            self.assertEqual(original, [3, 1, 2])

    def test_estabilidade(self):
        dados = [("b", 1), ("a", 1), ("c", 0), ("d", 1)]
        for nome in ("merge_sort", "insertion_sort"):
            resultado, _ = ordenar(dados, nome, chave=lambda t: t[1])
            self.assertEqual([t[0] for t in resultado], ["c", "b", "a", "d"], nome)

    def test_insertion_melhor_caso_linear(self):
        n = 500
        _, m = ordenar(list(range(n)), "insertion_sort")
        self.assertEqual(m.comparacoes, n - 1)                     # O(n)

    def test_insertion_pior_caso_quadratico(self):
        n = 500
        _, m = ordenar(list(range(n, 0, -1)), "insertion_sort")
        self.assertEqual(m.comparacoes, n * (n - 1) // 2)          # O(n^2)

    def test_merge_limite_n_log_n(self):
        import math
        n = 1024
        _, m = ordenar(list(range(n, 0, -1)), "merge_sort")
        self.assertLessEqual(m.comparacoes, n * math.log2(n))      # O(n log n)


if __name__ == "__main__":
    unittest.main()
