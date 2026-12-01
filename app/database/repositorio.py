"""
Camada de persistencia (Repository) sobre SQLite.

Responsabilidade unica: executar SQL. Nenhuma regra de negocio aqui.
Regra do projeto: nenhum SELECT usa ORDER BY. Os registros voltam na ordem
que o banco quiser e sao ordenados na aplicacao (app/algoritmos).
"""

import json
import os
import sqlite3
import threading

CAMINHO_SCHEMA = os.path.join(os.path.dirname(__file__), "schema.sql")


class Repositorio:
    def __init__(self, caminho_db):
        pasta = os.path.dirname(os.path.abspath(caminho_db))
        os.makedirs(pasta, exist_ok=True)
        self.caminho_db = caminho_db
        # check_same_thread=False: o Flask atende requisicoes em threads;
        # o acesso e serializado pela trava abaixo.
        self.conexao = sqlite3.connect(caminho_db, check_same_thread=False)
        self.conexao.row_factory = sqlite3.Row
        self.conexao.execute("PRAGMA foreign_keys = ON")
        self.trava = threading.RLock()
        self._criar_schema()

    def _criar_schema(self):
        with open(CAMINHO_SCHEMA, encoding="utf-8") as arquivo:
            self.conexao.executescript(arquivo.read())
        self.conexao.commit()

    def transacao(self):
        """Uso: with repo.transacao(): ... -> COMMIT no sucesso, ROLLBACK no erro."""
        return self.conexao

    def fechar(self):
        self.conexao.close()

    # ------------------------- ocorrencias -------------------------

    def inserir_ocorrencia(self, dados):
        cursor = self.conexao.execute(
            """INSERT INTO ocorrencias
               (nome, idade, perfil, setor, queixa, classificacao, status, hora_entrada)
               VALUES (:nome, :idade, :perfil, :setor, :queixa, :classificacao,
                       'AGUARDANDO', :hora_entrada)""",
            dados,
        )
        return cursor.lastrowid

    def atualizar_ocorrencia(self, ocorrencia_id, **campos):
        colunas = ", ".join(f"{nome} = :{nome}" for nome in campos)
        campos["id"] = ocorrencia_id
        self.conexao.execute(f"UPDATE ocorrencias SET {colunas} WHERE id = :id", campos)

    def excluir_ocorrencia(self, ocorrencia_id):
        self.conexao.execute("DELETE FROM ocorrencias WHERE id = ?", (ocorrencia_id,))

    def buscar_ocorrencia(self, ocorrencia_id):
        linha = self.conexao.execute(
            "SELECT * FROM ocorrencias WHERE id = ?", (ocorrencia_id,)
        ).fetchone()
        return dict(linha) if linha else None

    def listar_ocorrencias(self, status=None):
        """SEM ORDER BY - ordem definida depois pelo algoritmo escolhido."""
        if status:
            linhas = self.conexao.execute(
                "SELECT * FROM ocorrencias WHERE status = ?", (status,)
            ).fetchall()
        else:
            linhas = self.conexao.execute("SELECT * FROM ocorrencias").fetchall()
        return [dict(l) for l in linhas]

    # --------------------------- eventos ---------------------------

    def inserir_evento(self, ocorrencia_id, tipo, descricao, hora):
        cursor = self.conexao.execute(
            "INSERT INTO eventos (ocorrencia_id, tipo, descricao, hora) VALUES (?, ?, ?, ?)",
            (ocorrencia_id, tipo, descricao, hora),
        )
        return cursor.lastrowid

    def excluir_evento(self, evento_id):
        self.conexao.execute("DELETE FROM eventos WHERE id = ?", (evento_id,))

    def listar_eventos(self):
        return [dict(l) for l in self.conexao.execute("SELECT * FROM eventos").fetchall()]

    # ---------------------------- acoes ----------------------------

    def inserir_acao(self, tipo, dados, hora):
        cursor = self.conexao.execute(
            "INSERT INTO acoes (tipo, dados, hora) VALUES (?, ?, ?)",
            (tipo, json.dumps(dados, ensure_ascii=False), hora),
        )
        return cursor.lastrowid

    def excluir_acao(self, acao_id):
        self.conexao.execute("DELETE FROM acoes WHERE id = ?", (acao_id,))

    def limpar_acoes(self):
        self.conexao.execute("DELETE FROM acoes")

    def listar_acoes(self):
        linhas = self.conexao.execute("SELECT * FROM acoes").fetchall()
        resultado = []
        for l in linhas:
            acao = dict(l)
            acao["dados"] = json.loads(acao["dados"])
            resultado.append(acao)
        return resultado
