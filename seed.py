"""
Popula o banco com um cenario de demonstracao (dia de corrida).

Uso:
    python seed.py            -> recria data/posto_medico.db com dados de exemplo
    python seed.py --vazio    -> recria o banco vazio

O historico de acoes (Pilha) e limpo ao final para a apresentacao comecar
com o "Desfazer" vazio.
"""

import os
import random
import sys
from datetime import datetime, timedelta

from app.servicos import PostoMedico

CAMINHO_DB = os.path.join("data", "posto_medico.db")

PACIENTES = [
    ("Marina Albuquerque", 34, "PUBLICO", "Arquibancada A", "Desidratacao e tontura", "AMARELO"),
    ("Joao Pedro Santana", 22, "PUBLICO", "Setor G", "Corte superficial na mao", "VERDE"),
    ("Ricardo Okamoto", 51, "STAFF", "Portao 7", "Dor toracica ha 20 minutos", "LARANJA"),
    ("Ana Beatriz Lemos", 29, "IMPRENSA", "Sala de Imprensa", "Enxaqueca", "VERDE"),
    ("Carlos Henrique Duarte", 67, "PUBLICO", "Arquibancada B", "Queda com dor no punho", "AMARELO"),
    ("Thiago Martins", 41, "EQUIPE", "Paddock", "Queimadura leve no antebraco", "AMARELO"),
    ("Luiza Fernandes", 19, "PUBLICO", "Setor A", "Crise de ansiedade", "VERDE"),
    ("Eduardo Rocha", 58, "PUBLICO", "Estacionamento E3", "Hipoglicemia", "LARANJA"),
    ("Patricia Nogueira", 45, "STAFF", "Area de Alimentacao", "Picada de inseto", "AZUL"),
    ("Gustavo Ribeiro", 27, "EQUIPE", "Pit Lane", "Entorse de tornozelo", "VERDE"),
    ("Helena Castro", 72, "PUBLICO", "Arquibancada A", "Mal-estar e sudorese", "AMARELO"),
    ("Bruno Azevedo", 33, "PUBLICO", "Setor G", "Sangramento nasal", "VERDE"),
    ("Fernanda Lima", 38, "STAFF", "Centro de Controle", "Dor de cabeca", "AZUL"),
    ("Mateus Oliveira", 24, "PILOTO", "Paddock", "Avaliacao pos-incidente em pista", "LARANJA"),
    ("Sofia Mendes", 8, "PUBLICO", "Area Familia", "Febre", "AMARELO"),
    ("Camila Duarte", 31, "PUBLICO", "Portao 3", "Bolha nos pes", "AZUL"),
    ("Andre Vasconcelos", 55, "EQUIPE", "Paddock", "Corpo estranho no olho", "AMARELO"),
    ("Isabela Prado", 26, "IMPRENSA", "Grid", "Insolacao", "AMARELO"),
    ("Vinicius Moraes", 36, "PUBLICO", "Setor A", "Dor abdominal", "VERDE"),
    ("Juliana Barros", 62, "PUBLICO", "Arquibancada A", "Pressao alta", "LARANJA"),
    ("Pedro Henrique Lopes", 17, "PUBLICO", "Setor G", "Escoriacao no joelho", "AZUL"),
    ("Rafael Teixeira", 49, "PUBLICO", "Arquibancada B", "Desmaio (sincope)", "VERMELHO"),
]

EVOLUCOES = {
    "EVOLUCAO": ["Sinais vitais estaveis. PA 13x8, FC 88.", "Paciente consciente e orientado.",
                 "Melhora parcial dos sintomas.", "Reavaliado pelo medico plantonista."],
    "MEDICACAO": ["Administrado soro fisiologico 500 ml.", "Administrada dipirona 1 g IV.",
                  "Curativo realizado e analgesico oral."],
    "EXAME": ["Glicemia capilar: 62 mg/dL.", "ECG sem alteracoes agudas.", "Saturacao 97% em ar ambiente."],
}


def popular(posto, gerador):
    relogio = datetime.now().replace(microsecond=0) - timedelta(minutes=400)

    def tique(minimo, maximo):
        nonlocal relogio
        relogio += timedelta(minutes=gerador.randint(minimo, maximo))
        return relogio.isoformat()

    def atender(oc):
        opcoes = [(tipo, texto) for tipo, textos in EVOLUCOES.items() for texto in textos]
        for tipo, texto in gerador.sample(opcoes, gerador.randint(1, 3)):   # sem repeticao
            posto.evoluir(oc["id"], texto, tipo, hora=tique(1, 5))

    def finalizar_primeiro_leito():
        for oc_id in posto.leitos:
            if oc_id is not None:
                oc = posto.ocorrencias[oc_id]
                desfecho = "REMOCAO" if oc["classificacao"] in ("VERMELHO", "LARANJA") \
                    and gerador.random() < 0.6 else gerador.choice(["ALTA", "ALTA", "ALTA", "RECUSA"])
                obs = "Removido em UTI movel para hospital de referencia." if desfecho == "REMOCAO" else ""
                posto.finalizar(oc_id, desfecho, obs, hora=tique(2, 8))
                return

    # chegadas ao longo da tarde intercaladas com ciclos de atendimento:
    # chama (prioridade + FIFO), evolui e libera leito quando lotado
    for indice, p in enumerate(PACIENTES):
        posto.registrar(*p, hora=tique(3, 9))
        if indice >= 14:
            continue                    # ultimos pacientes ficam aguardando na fila
        if indice % 2 == 1 or p[5] in ("VERMELHO", "LARANJA"):
            if posto.leitos.primeira_posicao_livre() == -1:
                finalizar_primeiro_leito()
            oc = posto.chamar_proximo(hora=tique(1, 3))
            atender(oc)

    # deixa um leito livre para a demonstracao comecar pelo "Chamar proximo"
    if posto.leitos.primeira_posicao_livre() == -1:
        finalizar_primeiro_leito()
    posto.limpar_historico()
    return relogio


def ancorar_no_presente(posto, ultimo_horario):
    """Desloca todos os horarios para o cenario terminar ~2 minutos atras."""
    deslocamento = int((datetime.now() - ultimo_horario).total_seconds()) - 120
    ajuste = f"{deslocamento:+d} seconds"
    formato = "%Y-%m-%dT%H:%M:%S"
    with posto.repo.transacao() as conexao:
        for coluna in ("hora_entrada", "hora_chamada", "hora_saida"):
            conexao.execute(f"UPDATE ocorrencias SET {coluna} = strftime(?, {coluna}, ?) "
                            f"WHERE {coluna} IS NOT NULL", (formato, ajuste))
        conexao.execute("UPDATE eventos SET hora = strftime(?, hora, ?)", (formato, ajuste))


def main():
    vazio = "--vazio" in sys.argv
    if os.path.exists(CAMINHO_DB):
        os.remove(CAMINHO_DB)
    posto = PostoMedico(CAMINHO_DB)
    if not vazio:
        ultimo = popular(posto, random.Random(2026))
        ancorar_no_presente(posto, ultimo)
        posto = PostoMedico(CAMINHO_DB)      # recarrega estruturas com horarios ajustados
    estado = posto.estado()
    print(f"Banco criado em {CAMINHO_DB}")
    print(f"Ocorrencias: {estado['total']} | Aguardando: {estado['contagem']['AGUARDANDO']} | "
          f"Em atendimento: {estado['contagem']['EM_ATENDIMENTO']} | "
          f"Finalizadas: {estado['contagem']['FINALIZADA']}")
    posto.repo.fechar()


if __name__ == "__main__":
    main()
