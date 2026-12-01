"""
Servico central do Posto Medico de Evento.

Orquestra as estruturas lineares em memoria e a persistencia em SQLite.
CLI e API web chamam SOMENTE esta classe (mesma regra para as duas interfaces).

Mapa de estruturas:
    filas[classificacao] -> Fila (FIFO)          : espera por nivel de risco
    leitos               -> Vetor (capacidade fixa): leitos fisicos do posto
    historico            -> Pilha (LIFO)         : auditoria + desfazer
    linhas_do_tempo[id]  -> Lista Dupla          : prontuario navegavel
    ocorrencias[id]      -> dict (indice auxiliar): busca O(1) por id

Fluxo de uma ocorrencia:
    registrar -> [Fila] -> chamar_proximo -> [Vetor leito] -> evoluir* -> finalizar
    Cada passo grava um no na [Lista Dupla] e empilha uma acao na [Pilha].

Consistencia:
    Toda operacao altera o banco dentro de uma transacao e so depois altera a
    memoria. Se o banco falhar, a memoria nao muda.
"""

import random
import threading
import time
import unicodedata
from datetime import datetime

from app.algoritmos import ordenar, COMPLEXIDADE
from app.database import Repositorio
from app.estruturas import Fila, Pilha, ListaDuplamenteEncadeada, Vetor

# Protocolo de Manchester: ordem de prioridade (indice menor = mais grave)
CLASSIFICACOES = ["VERMELHO", "LARANJA", "AMARELO", "VERDE", "AZUL"]
PRIORIDADE = {c: i for i, c in enumerate(CLASSIFICACOES)}
TEMPO_ALVO_MIN = {"VERMELHO": 0, "LARANJA": 10, "AMARELO": 60, "VERDE": 120, "AZUL": 240}
PERFIS = ["PUBLICO", "STAFF", "EQUIPE", "PILOTO", "IMPRENSA"]
DESFECHOS = ["ALTA", "REMOCAO", "RECUSA", "OBITO"]
CHAVES_RELATORIO = ["prioridade", "hora_entrada", "espera", "nome", "idade", "setor"]


def agora():
    return datetime.now().isoformat(timespec="seconds")


def _minutos_entre(inicio_iso, fim_iso):
    inicio = datetime.fromisoformat(inicio_iso)
    fim = datetime.fromisoformat(fim_iso)
    return round((fim - inicio).total_seconds() / 60, 1)


def _normalizar_texto(texto):
    """Remove acentos e caixa para ordenacao alfabetica correta (A = a = A)."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).lower()


class ErroRegra(Exception):
    """Violacao de regra de negocio (mensagem exibida ao usuario)."""


class PostoMedico:
    def __init__(self, caminho_db="data/posto_medico.db", qtd_leitos=4):
        self.repo = Repositorio(caminho_db)
        self.trava = threading.RLock()
        self.qtd_leitos = qtd_leitos
        self._carregar_estado()

    # =================================================================
    # CARGA INICIAL: banco -> estruturas em memoria
    # Como nao existe ORDER BY, a ordem original e recuperada pelo id
    # (sequencia monotonica) usando Merge Sort: O(n log n).
    # =================================================================

    def _carregar_estado(self):
        self.filas = {c: Fila(c) for c in CLASSIFICACOES}
        self.leitos = Vetor(self.qtd_leitos)
        self.historico = Pilha()
        self.linhas_do_tempo = {}
        self.ocorrencias = {}

        ocorrencias, _ = ordenar(self.repo.listar_ocorrencias(), "merge_sort", chave=lambda o: o["id"])
        for oc in ocorrencias:
            self.ocorrencias[oc["id"]] = oc
            self.linhas_do_tempo[oc["id"]] = ListaDuplamenteEncadeada()
            if oc["status"] == "AGUARDANDO":
                self.filas[oc["classificacao"]].enfileirar(oc["id"])      # FIFO por id
            elif oc["status"] == "EM_ATENDIMENTO":
                if oc["leito"] is None or oc["leito"] >= self.qtd_leitos:
                    raise RuntimeError(f"Ocorrencia {oc['id']} em leito invalido")
                self.leitos.definir(oc["leito"], oc["id"])

        eventos, _ = ordenar(self.repo.listar_eventos(), "merge_sort", chave=lambda e: e["id"])
        for ev in eventos:
            self.linhas_do_tempo[ev["ocorrencia_id"]].inserir_fim(ev)

        acoes, _ = ordenar(self.repo.listar_acoes(), "merge_sort", chave=lambda a: a["id"])
        for acao in acoes:
            self.historico.empilhar(acao)                                  # base -> topo
        # cursor de cada linha do tempo comeca no ultimo registro
        for lista in self.linhas_do_tempo.values():
            lista.ir_fim()

    # =================================================================
    # AUXILIARES
    # =================================================================

    def _obter(self, ocorrencia_id):
        oc = self.ocorrencias.get(ocorrencia_id)              # indice hash O(1)
        if oc is None:
            raise ErroRegra(f"Ocorrencia #{ocorrencia_id} nao encontrada")
        return oc

    def _registrar_evento(self, ocorrencia_id, tipo, descricao, hora):
        """Grava o no no banco e devolve o dict (insercao na lista e feita depois)."""
        evento_id = self.repo.inserir_evento(ocorrencia_id, tipo, descricao, hora)
        return {"id": evento_id, "ocorrencia_id": ocorrencia_id, "tipo": tipo,
                "descricao": descricao, "hora": hora}

    def _empilhar_acao(self, tipo, dados, hora):
        acao_id = self.repo.inserir_acao(tipo, dados, hora)
        acao = {"id": acao_id, "tipo": tipo, "dados": dados, "hora": hora}
        return acao

    # =================================================================
    # 1) REGISTRAR  ->  Fila.enfileirar  O(1)
    # =================================================================

    def registrar(self, nome, idade, perfil, setor, queixa, classificacao, hora=None):
        nome, setor, queixa = (nome or "").strip(), (setor or "").strip(), (queixa or "").strip()
        perfil, classificacao = (perfil or "").upper(), (classificacao or "").upper()
        if not nome or not setor or not queixa:
            raise ErroRegra("Nome, setor e queixa sao obrigatorios")
        if classificacao not in PRIORIDADE:
            raise ErroRegra(f"Classificacao invalida. Use: {', '.join(CLASSIFICACOES)}")
        if perfil not in PERFIS:
            raise ErroRegra(f"Perfil invalido. Use: {', '.join(PERFIS)}")
        try:
            idade = int(idade)
        except (TypeError, ValueError):
            raise ErroRegra("Idade deve ser um numero inteiro")
        if not 0 <= idade <= 130:
            raise ErroRegra("Idade fora do intervalo 0-130")

        hora = hora or agora()
        with self.trava:
            with self.repo.transacao():
                oc_id = self.repo.inserir_ocorrencia({
                    "nome": nome, "idade": idade, "perfil": perfil, "setor": setor,
                    "queixa": queixa, "classificacao": classificacao, "hora_entrada": hora,
                })
                evento = self._registrar_evento(
                    oc_id, "ABERTURA", f"Ocorrencia aberta em {setor}. Queixa: {queixa}. "
                                       f"Classificacao {classificacao}.", hora)
                acao = self._empilhar_acao("REGISTRAR", {"ocorrencia_id": oc_id, "nome": nome}, hora)

            # memoria (somente apos COMMIT)
            self.ocorrencias[oc_id] = self.repo.buscar_ocorrencia(oc_id)
            self.linhas_do_tempo[oc_id] = ListaDuplamenteEncadeada()
            self.linhas_do_tempo[oc_id].inserir_fim(evento)
            self.filas[classificacao].enfileirar(oc_id)             # ENQUEUE
            self.historico.empilhar(acao)                           # PUSH
            return self.ocorrencias[oc_id]

    # =================================================================
    # 2) CHAMAR PROXIMO  ->  Fila.desenfileirar O(1) + Vetor.definir O(1)
    #    Percorre as 5 filas da mais grave para a menos grave: O(k), k = 5
    #    (constante). Dentro da fila escolhida vale FIFO.
    # =================================================================

    def chamar_proximo(self, hora=None):
        with self.trava:
            leito = self.leitos.primeira_posicao_livre()            # O(L)
            if leito == -1:
                raise ErroRegra("Todos os leitos estao ocupados. Finalize um atendimento.")
            fila = None
            for c in CLASSIFICACOES:                                # prioridade
                if not self.filas[c].esta_vazia():
                    fila = self.filas[c]
                    break
            if fila is None:
                raise ErroRegra("Nenhum paciente aguardando")

            oc_id = fila.espiar()                                   # PEEK antes de alterar
            hora = hora or agora()
            with self.repo.transacao():
                self.repo.atualizar_ocorrencia(oc_id, status="EM_ATENDIMENTO",
                                               leito=leito, hora_chamada=hora)
                evento = self._registrar_evento(oc_id, "CHAMADA",
                                                f"Chamado para o leito {leito + 1}.", hora)
                acao = self._empilhar_acao("CHAMAR", {"ocorrencia_id": oc_id, "leito": leito,
                                                      "evento_id": evento["id"],
                                                      "nome": self.ocorrencias[oc_id]["nome"]}, hora)

            fila.desenfileirar()                                    # DEQUEUE
            self.leitos.definir(leito, oc_id)                       # ocupa leito
            self.ocorrencias[oc_id] = self.repo.buscar_ocorrencia(oc_id)
            self.linhas_do_tempo[oc_id].inserir_fim(evento)
            self.historico.empilhar(acao)
            return self.ocorrencias[oc_id]

    # =================================================================
    # 3) EVOLUIR  ->  Lista Dupla.inserir_fim O(1)
    # =================================================================

    def evoluir(self, ocorrencia_id, descricao, tipo="EVOLUCAO", hora=None):
        tipo = (tipo or "EVOLUCAO").upper()
        if tipo not in ("EVOLUCAO", "MEDICACAO", "EXAME"):
            raise ErroRegra("Tipo de registro invalido (EVOLUCAO, MEDICACAO, EXAME)")
        descricao = (descricao or "").strip()
        if not descricao:
            raise ErroRegra("Descricao obrigatoria")
        with self.trava:
            oc = self._obter(ocorrencia_id)
            if oc["status"] != "EM_ATENDIMENTO":
                raise ErroRegra("So e possivel evoluir pacientes em atendimento")
            hora = hora or agora()
            with self.repo.transacao():
                evento = self._registrar_evento(ocorrencia_id, tipo, descricao, hora)
                acao = self._empilhar_acao("EVOLUIR", {"ocorrencia_id": ocorrencia_id,
                                                       "evento_id": evento["id"],
                                                       "nome": oc["nome"]}, hora)
            self.linhas_do_tempo[ocorrencia_id].inserir_fim(evento)
            self.historico.empilhar(acao)
            return evento

    # =================================================================
    # 4) FINALIZAR  ->  Vetor.liberar O(1) + Lista Dupla.inserir_fim O(1)
    # =================================================================

    def finalizar(self, ocorrencia_id, desfecho, observacao="", hora=None):
        desfecho = (desfecho or "").upper()
        if desfecho not in DESFECHOS:
            raise ErroRegra(f"Desfecho invalido. Use: {', '.join(DESFECHOS)}")
        with self.trava:
            oc = self._obter(ocorrencia_id)
            if oc["status"] != "EM_ATENDIMENTO":
                raise ErroRegra("So e possivel finalizar pacientes em atendimento")
            leito = oc["leito"]
            hora = hora or agora()
            texto = f"Desfecho: {desfecho}." + (f" {observacao.strip()}" if observacao else "")
            with self.repo.transacao():
                self.repo.atualizar_ocorrencia(ocorrencia_id, status="FINALIZADA", leito=None,
                                               desfecho=desfecho, hora_saida=hora)
                evento = self._registrar_evento(ocorrencia_id, "DESFECHO", texto, hora)
                acao = self._empilhar_acao("FINALIZAR", {"ocorrencia_id": ocorrencia_id,
                                                         "leito": leito, "evento_id": evento["id"],
                                                         "nome": oc["nome"]}, hora)
            self.leitos.liberar(leito)                              # libera leito
            self.ocorrencias[ocorrencia_id] = self.repo.buscar_ocorrencia(ocorrencia_id)
            self.linhas_do_tempo[ocorrencia_id].inserir_fim(evento)
            self.historico.empilhar(acao)
            return self.ocorrencias[ocorrencia_id]

    # =================================================================
    # 5) DESFAZER  ->  Pilha.desempilhar O(1)
    #    LIFO garante que a acao revertida e sempre a mais recente, entao o
    #    estado das outras estruturas esta exatamente como ela deixou.
    # =================================================================

    def desfazer(self):
        with self.trava:
            acao = self.historico.espiar()                          # PEEK
            if acao is None:
                raise ErroRegra("Nada para desfazer")
            dados = acao["dados"]
            oc_id = dados["ocorrencia_id"]
            oc = self._obter(oc_id)
            linha = self.linhas_do_tempo[oc_id]

            with self.repo.transacao():
                if acao["tipo"] == "REGISTRAR":
                    # reverte ENQUEUE: apaga ocorrencia (CASCADE apaga eventos)
                    self.repo.excluir_ocorrencia(oc_id)
                elif acao["tipo"] == "CHAMAR":
                    # reverte DEQUEUE: volta para AGUARDANDO
                    self.repo.atualizar_ocorrencia(oc_id, status="AGUARDANDO",
                                                   leito=None, hora_chamada=None)
                    self.repo.excluir_evento(dados["evento_id"])
                elif acao["tipo"] == "EVOLUIR":
                    self.repo.excluir_evento(dados["evento_id"])
                elif acao["tipo"] == "FINALIZAR":
                    self.repo.atualizar_ocorrencia(oc_id, status="EM_ATENDIMENTO",
                                                   leito=dados["leito"], desfecho=None,
                                                   hora_saida=None)
                    self.repo.excluir_evento(dados["evento_id"])
                self.repo.excluir_acao(acao["id"])

            # memoria
            if acao["tipo"] == "REGISTRAR":
                self.filas[oc["classificacao"]].remover_ultimo()    # O(n)
                del self.ocorrencias[oc_id]
                del self.linhas_do_tempo[oc_id]
            elif acao["tipo"] == "CHAMAR":
                self.leitos.liberar(dados["leito"])
                self.filas[oc["classificacao"]].restaurar_inicio(oc_id)   # O(1)
                linha.remover_fim()
                self.ocorrencias[oc_id] = self.repo.buscar_ocorrencia(oc_id)
            elif acao["tipo"] == "EVOLUIR":
                linha.remover_fim()                                 # O(1) lista dupla
            elif acao["tipo"] == "FINALIZAR":
                self.leitos.definir(dados["leito"], oc_id)
                linha.remover_fim()
                self.ocorrencias[oc_id] = self.repo.buscar_ocorrencia(oc_id)
            self.historico.desempilhar()                            # POP
            return acao

    def limpar_historico(self):
        with self.trava, self.repo.transacao():
            self.repo.limpar_acoes()
            self.historico = Pilha()

    # =================================================================
    # 6) LINHA DO TEMPO  ->  navegacao bidirecional O(1)
    # =================================================================

    def navegar(self, ocorrencia_id, direcao="atual"):
        with self.trava:
            self._obter(ocorrencia_id)
            lista = self.linhas_do_tempo[ocorrencia_id]
            movimentos = {
                "proximo": lista.avancar, "anterior": lista.voltar,
                "inicio": lista.ir_inicio, "fim": lista.ir_fim, "atual": lista.atual,
            }
            if direcao not in movimentos:
                raise ErroRegra("Direcao invalida (proximo, anterior, inicio, fim, atual)")
            movimentos[direcao]()
            return self.descrever_linha_do_tempo(ocorrencia_id)

    def descrever_linha_do_tempo(self, ocorrencia_id):
        lista = self.linhas_do_tempo[ocorrencia_id]
        return {
            "ocorrencia": self.ocorrencias[ocorrencia_id],
            "nos": lista.para_lista(),
            "cursor": lista.posicao_cursor(),
            "atual": lista.atual(),
            "tem_anterior": lista.tem_anterior(),
            "tem_proximo": lista.tem_proximo(),
            "tamanho": len(lista),
        }

    # =================================================================
    # 7) RELATORIO  ->  SELECT sem ORDER BY + ordenacao manual
    # =================================================================

    def _enriquecer(self, oc, referencia):
        """Campos calculados: espera (min) e prioridade numerica."""
        item = dict(oc)
        fim_espera = oc["hora_chamada"] or referencia
        item["espera_min"] = _minutos_entre(oc["hora_entrada"], fim_espera)
        item["prioridade"] = PRIORIDADE[oc["classificacao"]]
        item["fora_do_alvo"] = item["espera_min"] > TEMPO_ALVO_MIN[oc["classificacao"]]
        return item

    def relatorio(self, chave="prioridade", algoritmo="merge_sort", decrescente=False, status=None):
        if chave not in CHAVES_RELATORIO:
            raise ErroRegra(f"Chave invalida. Use: {', '.join(CHAVES_RELATORIO)}")
        if algoritmo not in COMPLEXIDADE:
            raise ErroRegra("Algoritmo invalido (merge_sort, insertion_sort, quick_sort)")
        if status and status not in ("AGUARDANDO", "EM_ATENDIMENTO", "FINALIZADA"):
            raise ErroRegra("Status invalido")
        with self.trava:
            linhas = self.repo.listar_ocorrencias(status)           # sem ORDER BY
        referencia = agora()
        dados = [self._enriquecer(oc, referencia) for oc in linhas]

        # chaves compostas (tupla) = criterio de desempate explicito
        extratores = {
            "prioridade": lambda o: (o["prioridade"], o["id"]),
            "hora_entrada": lambda o: o["hora_entrada"],
            "espera": lambda o: o["espera_min"],
            "nome": lambda o: _normalizar_texto(o["nome"]),
            "idade": lambda o: o["idade"],
            "setor": lambda o: (_normalizar_texto(o["setor"]), o["hora_entrada"]),
        }
        inicio = time.perf_counter()
        ordenados, metricas = ordenar(dados, algoritmo, extratores[chave], decrescente)
        tempo_ms = (time.perf_counter() - inicio) * 1000
        return {
            "registros": ordenados,
            "total": len(ordenados),
            "chave": chave,
            "decrescente": decrescente,
            "metricas": {**metricas.para_dict(), "tempo_ms": round(tempo_ms, 3)},
            "complexidade": COMPLEXIDADE[algoritmo],
        }

    # =================================================================
    # 8) BENCHMARK  ->  prova empirica da complexidade
    #    Mesmo n, tres cenarios: aleatorio, ja ordenado, ordem inversa.
    # =================================================================

    @staticmethod
    def benchmark(tamanhos=(100, 500, 1000, 2000), semente=42):
        gerador = random.Random(semente)
        resultado = []
        for n in tamanhos:
            if n > 5000:
                raise ErroRegra("Limite do benchmark: n <= 5000")
            base = [gerador.randint(0, n * 10) for _ in range(n)]
            crescente, _ = ordenar(base, "merge_sort")
            cenarios = {"aleatorio": base, "ordenado": crescente,
                        "inverso": [crescente[i] for i in range(n - 1, -1, -1)]}
            for nome_cenario, entrada in cenarios.items():
                for algoritmo in ("merge_sort", "insertion_sort", "quick_sort"):
                    t0 = time.perf_counter()
                    _, m = ordenar(entrada, algoritmo)
                    resultado.append({
                        "n": n, "cenario": nome_cenario, "algoritmo": algoritmo,
                        "comparacoes": m.comparacoes, "movimentacoes": m.movimentacoes,
                        "tempo_ms": round((time.perf_counter() - t0) * 1000, 3),
                    })
        return resultado

    # =================================================================
    # ESTADO COMPLETO (consumido pelo front e pela CLI)
    # =================================================================

    def estado(self):
        with self.trava:
            referencia = agora()
            filas = {}
            for c in CLASSIFICACOES:
                filas[c] = [self._enriquecer(self.ocorrencias[i], referencia) for i in self.filas[c]]
            leitos = []
            for i, oc_id in enumerate(self.leitos):
                leitos.append({"indice": i, "numero": i + 1,
                               "ocorrencia": None if oc_id is None else self.ocorrencias[oc_id]})
            pilha = self.historico.para_lista()                     # topo -> base
            contagem = {"AGUARDANDO": 0, "EM_ATENDIMENTO": 0, "FINALIZADA": 0}
            for oc in self.ocorrencias.values():
                contagem[oc["status"]] += 1
            return {
                "filas": filas,
                "leitos": leitos,
                "leitos_ocupados": self.leitos.ocupadas(),
                "pilha": pilha,
                "contagem": contagem,
                "total": len(self.ocorrencias),
                "classificacoes": CLASSIFICACOES,
                "tempo_alvo_min": TEMPO_ALVO_MIN,
            }
