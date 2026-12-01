"""
Pilha encadeada (LIFO - Last-In, First-Out).

Uso no sistema:
    Modulo de AUDITORIA / DESFAZER. Toda acao que altera o estado do posto
    (registrar, chamar, evoluir, finalizar) e empilhada. O botao "Desfazer"
    sempre reverte a ULTIMA acao feita. Reverter fora dessa ordem quebraria a
    consistencia (ex.: desfazer um registro de paciente que ja foi chamado),
    por isso a regra LIFO e uma necessidade tecnica.

Implementacao:
    - Lista simplesmente encadeada com ponteiro TOPO.
    - empilhar e desempilhar acontecem sempre no TOPO.

Complexidade:
    empilhar (push) ..... O(1)
    desempilhar (pop) ... O(1)
    topo (peek) ......... O(1)
    percorrer ........... O(n)
    Espaco .............. O(n)
"""


class NoPilha:
    __slots__ = ("dado", "abaixo")

    def __init__(self, dado):
        self.dado = dado
        self.abaixo = None   # ponteiro para o no imediatamente abaixo


class Pilha:
    def __init__(self):
        self.topo = None
        self._tamanho = 0

    def empilhar(self, dado):
        """PUSH - O(1): novo no vira o TOPO."""
        novo = NoPilha(dado)
        novo.abaixo = self.topo
        self.topo = novo
        self._tamanho += 1

    def desempilhar(self):
        """POP - O(1): remove e retorna o TOPO."""
        if self.esta_vazia():
            raise IndexError("Pilha vazia: nada para desfazer")
        removido = self.topo
        self.topo = removido.abaixo
        self._tamanho -= 1
        return removido.dado

    def espiar(self):
        """PEEK - O(1)."""
        return None if self.esta_vazia() else self.topo.dado

    def esta_vazia(self):
        return self._tamanho == 0

    def __len__(self):
        return self._tamanho

    def __iter__(self):
        """Percorre do TOPO para a BASE - O(n)."""
        atual = self.topo
        while atual is not None:
            yield atual.dado
            atual = atual.abaixo

    def para_lista(self):
        return [d for d in self]
