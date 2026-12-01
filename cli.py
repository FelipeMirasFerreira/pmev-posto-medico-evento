"""
Interface de terminal (CLI) do PMEV - usada na demonstracao obrigatoria.

Uso:
    python cli.py

Cada opcao do menu chama o mesmo servico usado pela interface web
(app/servicos/posto_medico.py) e desenha a estrutura afetada no terminal.
"""

import os
import sys

from app.servicos import (PostoMedico, ErroRegra, CLASSIFICACOES, PERFIS, DESFECHOS,
                          CHAVES_RELATORIO)

CAMINHO_DB = os.path.join("data", "posto_medico.db")

# Cores ANSI (desativadas automaticamente fora de terminal interativo)
if os.name == "nt":
    os.system("")   # habilita sequencias ANSI no terminal do Windows
USAR_COR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
CORES = {"VERMELHO": "41;97", "LARANJA": "48;5;208;30", "AMARELO": "43;30",
         "VERDE": "42;30", "AZUL": "44;97", "titulo": "1;36", "ok": "32", "erro": "31",
         "fraco": "2"}


def cor(texto, nome):
    if not USAR_COR or nome not in CORES:
        return texto
    return f"\033[{CORES[nome]}m{texto}\033[0m"


def titulo(texto):
    print()
    print(cor("=" * 70, "titulo"))
    print(cor(f" {texto}", "titulo"))
    print(cor("=" * 70, "titulo"))


def perguntar(rotulo, opcoes=None, padrao=None):
    sufixo = f" [{'/'.join(opcoes)}]" if opcoes else ""
    sufixo += f" (padrao: {padrao})" if padrao is not None else ""
    valor = input(f"  {rotulo}{sufixo}: ").strip()
    if not valor and padrao is not None:
        return padrao
    if opcoes:
        valor = valor.upper()
        # aceita numero da opcao ou o texto
        if valor.isdigit() and 1 <= int(valor) <= len(opcoes):
            return opcoes[int(valor) - 1]
    return valor


def etiqueta(classificacao):
    return cor(f" {classificacao:<8} ", classificacao)


# ------------------------- desenho das estruturas -------------------------

def desenhar_filas(posto):
    titulo("FILAS DE ESPERA (FIFO por classificacao de risco)")
    estado = posto.estado()
    for c in CLASSIFICACOES:
        fila = estado["filas"][c]
        if not fila:
            print(f"  {etiqueta(c)} INICIO -> (vazia) <- FIM")
            continue
        nos = " -> ".join(f"[#{o['id']} {o['nome'].split()[0]} {o['espera_min']:.0f}min]" for o in fila)
        print(f"  {etiqueta(c)} INICIO -> {nos} <- FIM")
    print(cor("  enfileirar O(1) no FIM | desenfileirar O(1) no INICIO", "fraco"))


def desenhar_leitos(posto):
    titulo(f"LEITOS (Vetor de capacidade {posto.leitos.capacidade})")
    for leito in posto.estado()["leitos"]:
        oc = leito["ocorrencia"]
        conteudo = "livre" if oc is None else f"#{oc['id']} {oc['nome']} ({oc['classificacao']})"
        print(f"  [indice {leito['indice']}] Leito {leito['numero']}: {conteudo}")
    print(cor("  acesso por indice O(1) | busca de leito livre O(n)", "fraco"))


def desenhar_pilha(posto):
    titulo("PILHA DE ACOES (LIFO - desfazer)")
    pilha = posto.estado()["pilha"]
    if not pilha:
        print("  (vazia)")
    for i, acao in enumerate(pilha):
        marcador = "TOPO ->" if i == 0 else "       "
        print(f"  {marcador} | {acao['tipo']:<10} #{acao['dados']['ocorrencia_id']:<4} "
              f"{acao['dados'].get('nome', ''):<25} {acao['hora'][11:16]} |")
    if pilha:
        print("          +" + "-" * 50 + "+  BASE")
    print(cor("  empilhar O(1) | desempilhar O(1)", "fraco"))


def desenhar_linha_do_tempo(info):
    oc = info["ocorrencia"]
    titulo(f"LINHA DO TEMPO #{oc['id']} - {oc['nome']} (Lista Duplamente Encadeada)")
    for i, no in enumerate(info["nos"]):
        cursor = ">>" if i == info["cursor"] else "  "
        print(f"  {cursor} [{i}] {no['hora'][11:16]} {no['tipo']:<10} {no['descricao']}")
    print()
    atual = info["atual"]
    print(f"  CURSOR no no {info['cursor']} de {info['tamanho'] - 1}: {atual['tipo']}")
    print(f"  NULL <- anterior: {'sim' if info['tem_anterior'] else 'NULL'} | "
          f"proximo: {'sim' if info['tem_proximo'] else 'NULL'} -> NULL")


# ------------------------------- acoes -------------------------------

def acao_registrar(posto):
    titulo("REGISTRAR OCORRENCIA -> Fila.enfileirar")
    nome = perguntar("Nome do paciente")
    idade = perguntar("Idade")
    for i, p in enumerate(PERFIS, 1):
        print(f"    {i}. {p}")
    perfil = perguntar("Perfil", PERFIS, "PUBLICO")
    setor = perguntar("Setor / local")
    queixa = perguntar("Queixa principal")
    for i, c in enumerate(CLASSIFICACOES, 1):
        print(f"    {i}. {etiqueta(c)} {c}")
    classificacao = perguntar("Classificacao de risco", CLASSIFICACOES)
    oc = posto.registrar(nome, idade, perfil, setor, queixa, classificacao)
    print(cor(f"\n  Ocorrencia #{oc['id']} enfileirada na fila {oc['classificacao']}.", "ok"))
    desenhar_filas(posto)


def acao_chamar(posto):
    oc = posto.chamar_proximo()
    print(cor(f"\n  Chamado: #{oc['id']} {oc['nome']} ({oc['classificacao']}) "
              f"-> Leito {oc['leito'] + 1}", "ok"))
    desenhar_filas(posto)
    desenhar_leitos(posto)


def _escolher_em_atendimento(posto):
    desenhar_leitos(posto)
    if posto.leitos.ocupadas() == 0:
        raise ErroRegra("Nenhum paciente em atendimento")
    return int(perguntar("Numero da ocorrencia (#)"))


def acao_evoluir(posto):
    oc_id = _escolher_em_atendimento(posto)
    tipos = ["EVOLUCAO", "MEDICACAO", "EXAME"]
    for i, t in enumerate(tipos, 1):
        print(f"    {i}. {t}")
    tipo = perguntar("Tipo de registro", tipos, "EVOLUCAO")
    descricao = perguntar("Descricao")
    posto.evoluir(oc_id, descricao, tipo)
    print(cor("\n  Registro inserido no FIM da linha do tempo.", "ok"))


def acao_finalizar(posto):
    oc_id = _escolher_em_atendimento(posto)
    for i, d in enumerate(DESFECHOS, 1):
        print(f"    {i}. {d}")
    desfecho = perguntar("Desfecho", DESFECHOS, "ALTA")
    observacao = perguntar("Observacao (opcional)", padrao="")
    posto.finalizar(oc_id, desfecho, observacao)
    print(cor("\n  Atendimento finalizado e leito liberado.", "ok"))
    desenhar_leitos(posto)


def acao_desfazer(posto):
    acao = posto.desfazer()
    print(cor(f"\n  Desfeito (POP): {acao['tipo']} da ocorrencia #{acao['dados']['ocorrencia_id']}", "ok"))
    desenhar_pilha(posto)


def acao_linha_do_tempo(posto):
    oc_id = int(perguntar("Numero da ocorrencia (#)"))
    info = posto.navegar(oc_id, "atual")
    comandos = {"p": "proximo", "a": "anterior", "i": "inicio", "f": "fim"}
    while True:
        desenhar_linha_do_tempo(info)
        escolha = input("\n  [a] anterior  [p] proximo  [i] inicio  [f] fim  [s] sair: ").strip().lower()
        if escolha == "s":
            return
        if escolha in comandos:
            info = posto.navegar(oc_id, comandos[escolha])


def acao_relatorio(posto):
    titulo("RELATORIO ORDENADO (SELECT sem ORDER BY + ordenacao manual)")
    for i, ch in enumerate(CHAVES_RELATORIO, 1):
        print(f"    {i}. {ch}")
    chave = perguntar("Ordenar por", [c.upper() for c in CHAVES_RELATORIO], "PRIORIDADE").lower()
    algoritmos = ["MERGE_SORT", "INSERTION_SORT", "QUICK_SORT"]
    for i, a in enumerate(algoritmos, 1):
        print(f"    {i}. {a}")
    algoritmo = perguntar("Algoritmo", algoritmos, "MERGE_SORT").lower()
    decrescente = perguntar("Decrescente? (s/n)", padrao="n").lower() == "s"
    status_op = ["TODOS", "AGUARDANDO", "EM_ATENDIMENTO", "FINALIZADA"]
    status = perguntar("Filtrar status", status_op, "TODOS")
    r = posto.relatorio(chave, algoritmo, decrescente, None if status == "TODOS" else status)

    print()
    print(f"  {'#':>3}  {'CLASSIF.':<11}{'NOME':<26}{'ID':>3}  {'SETOR':<20}{'ENTRADA':<7}{'ESPERA':>8}  STATUS")
    print("  " + "-" * 92)
    for o in r["registros"]:
        print(f"  {o['id']:>3}  {etiqueta(o['classificacao'])} {o['nome'][:25]:<26}{o['idade']:>3}  "
              f"{o['setor'][:19]:<20}{o['hora_entrada'][11:16]:<7}{o['espera_min']:>6.0f}m  {o['status']}")
    m, cx = r["metricas"], r["complexidade"]
    print()
    print(f"  Algoritmo: {m['algoritmo']} | n = {r['total']} | comparacoes = {m['comparacoes']} | "
          f"movimentacoes = {m['movimentacoes']} | tempo = {m['tempo_ms']} ms")
    print(f"  Complexidade: melhor {cx['melhor']} | medio {cx['medio']} | pior {cx['pior']} | "
          f"espaco {cx['espaco']} | estavel: {'sim' if cx['estavel'] else 'nao'}")


def acao_benchmark(posto):
    titulo("BENCHMARK - comparacoes por algoritmo e cenario")
    resultado = posto.benchmark((100, 500, 1000, 2000))
    print(f"  {'n':>5}  {'cenario':<10}{'merge_sort':>14}{'insertion_sort':>17}{'quick_sort':>14}")
    print("  " + "-" * 62)
    tabela = {}
    for r in resultado:
        tabela.setdefault((r["n"], r["cenario"]), {})[r["algoritmo"]] = r["comparacoes"]
    for (n, cenario), linha in tabela.items():
        print(f"  {n:>5}  {cenario:<10}{linha['merge_sort']:>14}{linha['insertion_sort']:>17}"
              f"{linha['quick_sort']:>14}")
    print(cor("\n  Insertion no 'inverso' cresce ~n^2/2; Merge cresce ~n log n em todos os cenarios.", "fraco"))


MENU = [
    ("Registrar ocorrencia            [Fila: enfileirar]", acao_registrar),
    ("Chamar proximo paciente         [Fila: desenfileirar + Vetor]", acao_chamar),
    ("Registrar evolucao/medicacao    [Lista Dupla: inserir_fim]", acao_evoluir),
    ("Finalizar atendimento           [Vetor: liberar]", acao_finalizar),
    ("Desfazer ultima acao            [Pilha: desempilhar]", acao_desfazer),
    ("Navegar linha do tempo          [Lista Dupla: anterior/proximo]", acao_linha_do_tempo),
    ("Ver filas de espera", desenhar_filas),
    ("Ver leitos", desenhar_leitos),
    ("Ver pilha de acoes", desenhar_pilha),
    ("Relatorio ordenado              [Merge / Insertion / Quick Sort]", acao_relatorio),
    ("Benchmark dos algoritmos", acao_benchmark),
]


def main():
    posto = PostoMedico(CAMINHO_DB)
    while True:
        estado = posto.estado()
        titulo("PMEV - POSTO MEDICO DE EVENTO")
        print(f"  Aguardando: {estado['contagem']['AGUARDANDO']} | "
              f"Leitos: {estado['leitos_ocupados']}/{posto.leitos.capacidade} | "
              f"Finalizadas: {estado['contagem']['FINALIZADA']} | "
              f"Acoes na pilha: {len(estado['pilha'])}")
        print()
        for i, (rotulo, _) in enumerate(MENU, 1):
            print(f"  {i:>2}. {rotulo}")
        print("   0. Sair")
        escolha = input("\n  Opcao: ").strip()
        if escolha == "0":
            posto.repo.fechar()
            print("  Encerrado.")
            return
        if not escolha.isdigit() or not 1 <= int(escolha) <= len(MENU):
            print(cor("  Opcao invalida.", "erro"))
            continue
        try:
            MENU[int(escolha) - 1][1](posto)
        except ErroRegra as erro:
            print(cor(f"\n  Regra: {erro}", "erro"))
        except ValueError:
            print(cor("\n  Valor invalido.", "erro"))
        input(cor("\n  Enter para continuar...", "fraco"))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n  Encerrado.")
