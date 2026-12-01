"""
API REST (Flask) - camada fina sobre o servico PostoMedico.

Nenhuma regra de negocio aqui: cada rota valida o formato da requisicao,
chama o servico e devolve JSON. ErroRegra vira HTTP 400 com a mensagem.

Rotas:
    GET  /                                  -> interface web
    GET  /api/estado                        -> filas, leitos, pilha, contadores
    POST /api/ocorrencias                   -> registrar        (Fila.enfileirar)
    POST /api/chamar                        -> chamar proximo   (Fila.desenfileirar)
    POST /api/ocorrencias/<id>/evolucao     -> evoluir          (Lista Dupla.inserir_fim)
    POST /api/ocorrencias/<id>/finalizar    -> finalizar        (Vetor.liberar)
    POST /api/desfazer                      -> desfazer         (Pilha.desempilhar)
    GET  /api/ocorrencias/<id>/linha-do-tempo?direcao=...  -> navegacao bidirecional
    GET  /api/relatorio?chave=&algoritmo=&ordem=&status=   -> ordenacao manual
    GET  /api/benchmark?n=100,500,1000                     -> comparacao empirica
"""

from flask import Flask, jsonify, render_template, request

from app.servicos import (ErroRegra, CLASSIFICACOES, PERFIS, DESFECHOS, CHAVES_RELATORIO,
                          TEMPO_ALVO_MIN)


def criar_app(posto):
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    @app.errorhandler(ErroRegra)
    def erro_regra(erro):
        return jsonify({"erro": str(erro)}), 400

    def corpo():
        return request.get_json(silent=True) or {}

    # ----------------------------- pagina -----------------------------

    @app.get("/")
    def index():
        return render_template("index.html")

    # ----------------------------- leitura ----------------------------

    @app.get("/api/estado")
    def estado():
        return jsonify(posto.estado())

    @app.get("/api/opcoes")
    def opcoes():
        return jsonify({"classificacoes": CLASSIFICACOES, "perfis": PERFIS,
                        "desfechos": DESFECHOS, "chaves": CHAVES_RELATORIO,
                        "tempo_alvo_min": TEMPO_ALVO_MIN})

    # ---------------------------- operacoes ---------------------------

    @app.post("/api/ocorrencias")
    def registrar():
        d = corpo()
        oc = posto.registrar(d.get("nome"), d.get("idade"), d.get("perfil"), d.get("setor"),
                             d.get("queixa"), d.get("classificacao"))
        return jsonify({"ocorrencia": oc, "operacao": f"ENQUEUE na fila {oc['classificacao']}"}), 201

    @app.post("/api/chamar")
    def chamar():
        oc = posto.chamar_proximo()
        return jsonify({"ocorrencia": oc,
                        "operacao": f"DEQUEUE da fila {oc['classificacao']} -> leito {oc['leito'] + 1}"})

    @app.post("/api/ocorrencias/<int:oc_id>/evolucao")
    def evoluir(oc_id):
        d = corpo()
        evento = posto.evoluir(oc_id, d.get("descricao"), d.get("tipo", "EVOLUCAO"))
        return jsonify({"evento": evento, "operacao": "INSERT no fim da lista dupla"}), 201

    @app.post("/api/ocorrencias/<int:oc_id>/finalizar")
    def finalizar(oc_id):
        d = corpo()
        oc = posto.finalizar(oc_id, d.get("desfecho"), d.get("observacao", ""))
        return jsonify({"ocorrencia": oc, "operacao": "Leito liberado no vetor"})

    @app.post("/api/desfazer")
    def desfazer():
        acao = posto.desfazer()
        return jsonify({"acao": acao, "operacao": f"POP: {acao['tipo']} revertido"})

    # ------------------------- linha do tempo -------------------------

    @app.get("/api/ocorrencias/<int:oc_id>/linha-do-tempo")
    def linha_do_tempo(oc_id):
        return jsonify(posto.navegar(oc_id, request.args.get("direcao", "atual")))

    # ---------------------------- relatorio ---------------------------

    @app.get("/api/relatorio")
    def relatorio():
        a = request.args
        return jsonify(posto.relatorio(
            chave=a.get("chave", "prioridade"),
            algoritmo=a.get("algoritmo", "merge_sort"),
            decrescente=a.get("ordem", "asc") == "desc",
            status=a.get("status") or None,
        ))

    @app.get("/api/benchmark")
    def benchmark():
        bruto = request.args.get("n", "100,500,1000,2000")
        try:
            tamanhos = tuple(int(x) for x in bruto.split(",") if x.strip())
        except ValueError:
            raise ErroRegra("Parametro n deve ser lista de inteiros: 100,500,1000")
        if not tamanhos or any(n < 1 for n in tamanhos):
            raise ErroRegra("Informe tamanhos positivos")
        return jsonify(posto.benchmark(tamanhos))

    return app
