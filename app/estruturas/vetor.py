"""
Vetor estatico de capacidade fixa.

Uso no sistema:
    LEITOS do posto medico. O posto tem um numero fixo de leitos (capacidade
    fisica), cada um identificado por um indice. O acesso ao leito N e direto,
    sem percorrer nada, por isso um vetor indexado e a estrutura adequada.

Implementacao:
    - Area de memoria pre-alocada com tamanho fixo (capacidade).
    - Posicao vazia = None. Nao cresce nem encolhe.

Complexidade:
    obter(i) / definir(i) / liberar(i) ... O(1)  - acesso por indice
    primeira_posicao_livre ............... O(n)  - busca linear
    Espaco ............................... O(capacidade)
"""


class Vetor:
    def __init__(self, capacidade):
        if capacidade <= 0:
            raise ValueError("Capacidade deve ser positiva")
        self.capacidade = capacidade
        self._dados = [None] * capacidade   # alocacao unica, tamanho fixo

    def _validar(self, indice):
        if not 0 <= indice < self.capacidade:
            raise IndexError(f"Indice {indice} fora do vetor (0..{self.capacidade - 1})")

    def obter(self, indice):
        """O(1)."""
        self._validar(indice)
        return self._dados[indice]

    def definir(self, indice, valor):
        """O(1). Recusa sobrescrever posicao ocupada."""
        self._validar(indice)
        if self._dados[indice] is not None:
            raise ValueError(f"Posicao {indice} ja ocupada")
        self._dados[indice] = valor

    def liberar(self, indice):
        """O(1): esvazia a posicao e retorna o valor que estava nela."""
        self._validar(indice)
        valor = self._dados[indice]
        self._dados[indice] = None
        return valor

    def primeira_posicao_livre(self):
        """O(n): busca linear pela primeira posicao None. -1 se cheio."""
        for i in range(self.capacidade):
            if self._dados[i] is None:
                return i
        return -1

    def buscar(self, predicado):
        """O(n): indice do primeiro elemento que satisfaz o predicado."""
        for i in range(self.capacidade):
            if self._dados[i] is not None and predicado(self._dados[i]):
                return i
        return -1

    def ocupadas(self):
        total = 0
        for i in range(self.capacidade):
            if self._dados[i] is not None:
                total += 1
        return total

    def __len__(self):
        return self.capacidade

    def __iter__(self):
        for i in range(self.capacidade):
            yield self._dados[i]
