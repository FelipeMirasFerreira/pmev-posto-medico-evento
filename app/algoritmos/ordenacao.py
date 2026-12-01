"""
Algoritmos de ordenacao implementados manualmente.

Restricao do projeto: proibido usar sorted(), list.sort() ou ORDER BY na
consulta de visualizacao. Toda ordenacao do relatorio passa por este modulo.

Todos os algoritmos:
    - recebem uma sequencia e uma funcao "chave" (extrai o campo de comparacao);
    - NAO alteram a sequencia original (trabalham em copia);
    - retornam (lista_ordenada, metricas) com o numero de COMPARACOES e
      MOVIMENTACOES, usados na apresentacao para comprovar a complexidade.

Resumo de complexidade:
                    Melhor        Medio         Pior          Espaco     Estavel
    Merge Sort      O(n log n)    O(n log n)    O(n log n)    O(n)       Sim
    Insertion Sort  O(n)          O(n^2)        O(n^2)        O(1)       Sim
    Quick Sort      O(n log n)    O(n log n)    O(n^2)        O(log n)   Nao
"""


class Metricas:
    """Contadores de custo. Comparacao = 1 teste entre duas chaves."""

    def __init__(self, algoritmo):
        self.algoritmo = algoritmo
        self.comparacoes = 0
        self.movimentacoes = 0

    def para_dict(self):
        return {
            "algoritmo": self.algoritmo,
            "comparacoes": self.comparacoes,
            "movimentacoes": self.movimentacoes,
        }


def _vem_antes(a, b, decrescente):
    """Regra de comparacao unica. Em empate retorna True (garante estabilidade)."""
    return a >= b if decrescente else a <= b


# =====================================================================
# MERGE SORT - divisao e conquista
#   1. DIVIDIR a lista ao meio ate sobrar 1 elemento   -> log n niveis
#   2. INTERCALAR (merge) as metades ja ordenadas      -> n operacoes por nivel
#   Total: n * log n em todos os casos.
# =====================================================================

def merge_sort(dados, chave=lambda x: x, decrescente=False):
    metricas = Metricas("merge_sort")
    itens = list(dados)
    # pre-calcula as chaves uma vez: O(n)
    pares = [(chave(item), item) for item in itens]
    ordenado = _merge_sort_rec(pares, decrescente, metricas)
    return [item for _, item in ordenado], metricas


def _merge_sort_rec(pares, decrescente, metricas):
    if len(pares) <= 1:                     # caso base
        return pares
    meio = len(pares) // 2                  # DIVIDIR
    esquerda = _merge_sort_rec(pares[:meio], decrescente, metricas)
    direita = _merge_sort_rec(pares[meio:], decrescente, metricas)
    return _intercalar(esquerda, direita, decrescente, metricas)   # CONQUISTAR


def _intercalar(esquerda, direita, decrescente, metricas):
    """MERGE: junta duas listas ordenadas em uma so - O(n)."""
    resultado = []
    i = j = 0
    while i < len(esquerda) and j < len(direita):
        metricas.comparacoes += 1
        # empate favorece a esquerda -> ESTAVEL
        if _vem_antes(esquerda[i][0], direita[j][0], decrescente):
            resultado.append(esquerda[i])
            i += 1
        else:
            resultado.append(direita[j])
            j += 1
        metricas.movimentacoes += 1
    while i < len(esquerda):                # sobra da esquerda
        resultado.append(esquerda[i])
        i += 1
        metricas.movimentacoes += 1
    while j < len(direita):                 # sobra da direita
        resultado.append(direita[j])
        j += 1
        metricas.movimentacoes += 1
    return resultado


# =====================================================================
# INSERTION SORT - insercao ordenada
#   Para cada elemento, desloca os maiores para a direita e insere na
#   posicao correta da parte ja ordenada.
#   Melhor caso (ja ordenado): 1 comparacao por elemento -> O(n)
#   Pior caso (ordem inversa): i comparacoes no passo i  -> O(n^2)
# =====================================================================

def insertion_sort(dados, chave=lambda x: x, decrescente=False):
    metricas = Metricas("insertion_sort")
    pares = [(chave(item), item) for item in dados]
    for i in range(1, len(pares)):
        atual = pares[i]
        j = i - 1
        while j >= 0:
            metricas.comparacoes += 1
            if _vem_antes(pares[j][0], atual[0], decrescente):
                break                        # posicao encontrada
            pares[j + 1] = pares[j]          # DESLOCAMENTO para a direita
            metricas.movimentacoes += 1
            j -= 1
        pares[j + 1] = atual                 # INSERCAO
        metricas.movimentacoes += 1
    return [item for _, item in pares], metricas


# =====================================================================
# QUICK SORT - particionamento (esquema de Lomuto, pivo = elemento central)
#   1. Escolhe um PIVO
#   2. PARTICIONA: menores a esquerda, maiores a direita
#   3. Repete recursivamente nas duas partes
#   Pivo central evita o pior caso em listas ja ordenadas, mas o pior caso
#   O(n^2) ainda existe (particoes sempre desbalanceadas). Nao e estavel.
# =====================================================================

def quick_sort(dados, chave=lambda x: x, decrescente=False):
    metricas = Metricas("quick_sort")
    pares = [(chave(item), item) for item in dados]
    _quick_sort_rec(pares, 0, len(pares) - 1, decrescente, metricas)
    return [item for _, item in pares], metricas


def _quick_sort_rec(pares, baixo, alto, decrescente, metricas):
    while baixo < alto:
        p = _particionar(pares, baixo, alto, decrescente, metricas)
        # recursao na parte menor, laco na maior -> pilha de chamadas O(log n)
        if p - baixo < alto - p:
            _quick_sort_rec(pares, baixo, p - 1, decrescente, metricas)
            baixo = p + 1
        else:
            _quick_sort_rec(pares, p + 1, alto, decrescente, metricas)
            alto = p - 1


def _particionar(pares, baixo, alto, decrescente, metricas):
    meio = (baixo + alto) // 2
    pares[meio], pares[alto] = pares[alto], pares[meio]   # pivo vai para o fim
    metricas.movimentacoes += 1
    pivo = pares[alto][0]
    i = baixo - 1
    for j in range(baixo, alto):
        metricas.comparacoes += 1
        if _vem_antes(pares[j][0], pivo, decrescente):
            i += 1
            pares[i], pares[j] = pares[j], pares[i]
            metricas.movimentacoes += 1
    pares[i + 1], pares[alto] = pares[alto], pares[i + 1]  # pivo na posicao final
    metricas.movimentacoes += 1
    return i + 1


ALGORITMOS = {
    "merge_sort": merge_sort,
    "insertion_sort": insertion_sort,
    "quick_sort": quick_sort,
}

COMPLEXIDADE = {
    "merge_sort": {"melhor": "O(n log n)", "medio": "O(n log n)", "pior": "O(n log n)",
                   "espaco": "O(n)", "estavel": True},
    "insertion_sort": {"melhor": "O(n)", "medio": "O(n^2)", "pior": "O(n^2)",
                       "espaco": "O(1)", "estavel": True},
    "quick_sort": {"melhor": "O(n log n)", "medio": "O(n log n)", "pior": "O(n^2)",
                   "espaco": "O(log n)", "estavel": False},
}


def ordenar(dados, algoritmo="merge_sort", chave=lambda x: x, decrescente=False):
    """Ponto unico de entrada usado pelo servico e pela API."""
    if algoritmo not in ALGORITMOS:
        raise ValueError(f"Algoritmo desconhecido: {algoritmo}")
    return ALGORITMOS[algoritmo](dados, chave=chave, decrescente=decrescente)
