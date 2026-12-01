"""Testes de integracao: servico + banco SQLite temporario."""

import os
import tempfile
import unittest

from app.servicos import PostoMedico, ErroRegra


class TestPostoMedico(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.pasta.name, "teste.db")
        self.posto = PostoMedico(self.db, qtd_leitos=2)

    def tearDown(self):
        self.posto.repo.fechar()
        self.pasta.cleanup()

    def registrar(self, nome, classificacao):
        return self.posto.registrar(nome, 30, "PUBLICO", "Setor A", "Dor", classificacao)

    def test_prioridade_e_fifo(self):
        a = self.registrar("A", "VERDE")
        b = self.registrar("B", "VERDE")
        c = self.registrar("C", "VERMELHO")
        self.assertEqual(self.posto.chamar_proximo()["id"], c["id"])   # mais grave primeiro
        self.assertEqual(self.posto.chamar_proximo()["id"], a["id"])   # FIFO dentro da faixa
        with self.assertRaises(ErroRegra):                             # leitos lotados
            self.posto.chamar_proximo()
        self.assertEqual(self.posto.filas["VERDE"].espiar(), b["id"])

    def test_desfazer_restaura_tudo(self):
        a = self.registrar("A", "AMARELO")
        self.posto.chamar_proximo()
        self.posto.evoluir(a["id"], "PA 12x8")
        self.posto.finalizar(a["id"], "ALTA")
        self.assertEqual(self.posto.leitos.ocupadas(), 0)

        self.posto.desfazer()   # FINALIZAR
        self.assertEqual(self.posto.ocorrencias[a["id"]]["status"], "EM_ATENDIMENTO")
        self.assertEqual(self.posto.leitos.ocupadas(), 1)
        self.posto.desfazer()   # EVOLUIR
        self.assertEqual(len(self.posto.linhas_do_tempo[a["id"]]), 2)
        self.posto.desfazer()   # CHAMAR
        self.assertEqual(self.posto.filas["AMARELO"].espiar(), a["id"])
        self.posto.desfazer()   # REGISTRAR
        self.assertEqual(self.posto.repo.listar_ocorrencias(), [])
        with self.assertRaises(ErroRegra):
            self.posto.desfazer()

    def test_persistencia_reconstroi_estruturas(self):
        a = self.registrar("A", "VERDE")
        b = self.registrar("B", "VERDE")
        self.posto.chamar_proximo()
        self.posto.repo.fechar()

        novo = PostoMedico(self.db, qtd_leitos=2)   # simula reinicio do sistema
        self.assertEqual(novo.filas["VERDE"].para_lista(), [b["id"]])
        self.assertEqual(novo.leitos.obter(0), a["id"])
        self.assertEqual(len(novo.historico), 3)
        self.assertEqual(novo.historico.espiar()["tipo"], "CHAMAR")
        self.posto = novo

    def test_relatorio_ordenado_sem_order_by(self):
        for nome, c in (("Zeca", "AZUL"), ("Ana", "VERMELHO"), ("Bia", "AMARELO")):
            self.registrar(nome, c)
        for algoritmo in ("merge_sort", "insertion_sort", "quick_sort"):
            r = self.posto.relatorio("prioridade", algoritmo)
            self.assertEqual([o["nome"] for o in r["registros"]], ["Ana", "Bia", "Zeca"])
            r = self.posto.relatorio("nome", algoritmo, decrescente=True)
            self.assertEqual([o["nome"] for o in r["registros"]], ["Zeca", "Bia", "Ana"])

    def test_validacoes(self):
        with self.assertRaises(ErroRegra):
            self.registrar("", "VERDE")
        with self.assertRaises(ErroRegra):
            self.registrar("X", "ROXO")
        a = self.registrar("A", "VERDE")
        with self.assertRaises(ErroRegra):
            self.posto.evoluir(a["id"], "texto")   # ainda nao foi chamado


if __name__ == "__main__":
    unittest.main()
