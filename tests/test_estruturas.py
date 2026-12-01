"""Testes unitarios das estruturas lineares (python -m unittest)."""

import unittest

from app.estruturas import Fila, Pilha, ListaDuplamenteEncadeada, Vetor


class TestFila(unittest.TestCase):
    def test_fifo(self):
        f = Fila()
        for x in (1, 2, 3):
            f.enfileirar(x)
        self.assertEqual([f.desenfileirar() for _ in range(3)], [1, 2, 3])
        self.assertTrue(f.esta_vazia())
        self.assertIsNone(f.fim)

    def test_vazia_gera_erro(self):
        with self.assertRaises(IndexError):
            Fila().desenfileirar()

    def test_reversoes(self):
        f = Fila()
        for x in (1, 2, 3):
            f.enfileirar(x)
        self.assertEqual(f.remover_ultimo(), 3)
        self.assertEqual(f.fim.dado, 2)
        primeiro = f.desenfileirar()
        f.restaurar_inicio(primeiro)
        self.assertEqual(f.para_lista(), [1, 2])
        self.assertEqual(len(f), 2)


class TestPilha(unittest.TestCase):
    def test_lifo(self):
        p = Pilha()
        for x in "abc":
            p.empilhar(x)
        self.assertEqual(p.espiar(), "c")
        self.assertEqual([p.desempilhar() for _ in range(3)], ["c", "b", "a"])

    def test_vazia_gera_erro(self):
        with self.assertRaises(IndexError):
            Pilha().desempilhar()


class TestListaDupla(unittest.TestCase):
    def setUp(self):
        self.l = ListaDuplamenteEncadeada()
        for x in (10, 20, 30):
            self.l.inserir_fim(x)

    def test_navegacao_bidirecional(self):
        self.assertEqual(self.l.atual(), 30)
        self.assertEqual(self.l.voltar(), 20)
        self.assertEqual(self.l.voltar(), 10)
        self.assertEqual(self.l.voltar(), 10)          # nao passa da cabeca
        self.assertEqual(self.l.avancar(), 20)
        self.assertEqual(self.l.ir_fim(), 30)
        self.assertEqual(self.l.avancar(), 30)         # nao passa da cauda

    def test_percursos(self):
        self.assertEqual(self.l.para_lista(), [10, 20, 30])
        self.assertEqual(list(self.l.percorrer_reverso()), [30, 20, 10])

    def test_remover_fim_ajusta_ponteiros(self):
        self.assertEqual(self.l.remover_fim(), 30)
        self.assertEqual(self.l.cauda.dado, 20)
        self.assertIsNone(self.l.cauda.proximo)
        self.assertEqual(self.l.atual(), 20)           # cursor recua junto


class TestVetor(unittest.TestCase):
    def test_capacidade_fixa(self):
        v = Vetor(2)
        v.definir(0, "a")
        self.assertEqual(v.primeira_posicao_livre(), 1)
        v.definir(1, "b")
        self.assertEqual(v.primeira_posicao_livre(), -1)
        with self.assertRaises(ValueError):
            v.definir(0, "c")
        with self.assertRaises(IndexError):
            v.obter(2)
        self.assertEqual(v.liberar(0), "a")
        self.assertEqual(v.ocupadas(), 1)


if __name__ == "__main__":
    unittest.main()
