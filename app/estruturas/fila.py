"""
Fila encadeada (FIFO - First-In, First-Out).

Uso no sistema:
    Cada classificacao de risco (Protocolo de Manchester) possui a sua propria
    Fila. Dentro do mesmo nivel de risco, quem chegou primeiro e atendido
    primeiro. Isso e uma regra de negocio obrigatoria do posto medico, por isso
    a estrutura e FIFO e nao uma lista comum.

Implementacao:
    - Lista simplesmente encadeada com dois ponteiros: INICIO (head) e FIM (tail).
    - enfileirar insere no FIM, desenfileirar remove do INICIO.
    - Nenhuma lista nativa do Python e usada para guardar os elementos.

Complexidade:
    enfileirar ........... O(1)  - acesso direto ao FIM
    desenfileirar ........ O(1)  - acesso direto ao INICIO
    espiar ............... O(1)
    restaurar_inicio ..... O(1)  - usado SOMENTE pelo desfazer (reverte desenfileirar)
    remover_ultimo ....... O(n)  - usado SOMENTE pelo desfazer (reverte enfileirar);
                                   lista simples nao tem ponteiro "anterior",
                                   entao e preciso percorrer ate o penultimo no
    percorrer ............ O(n)
    Espaco ............... O(n)
"""


class NoFila:
    """No da fila: guarda o dado e o ponteiro para o proximo no."""

    __slots__ = ("dado", "proximo")

    def __init__(self, dado):
        self.dado = dado
        self.proximo = None


class Fila:
    def __init__(self, nome=""):
        self.nome = nome
        self.inicio = None   # HEAD: proximo a ser atendido
        self.fim = None      # TAIL: ultimo que chegou
        self._tamanho = 0

    # ---------- operacoes principais (FIFO) ----------

    def enfileirar(self, dado):
        """ENQUEUE - O(1): novo no entra no FIM."""
        novo = NoFila(dado)
        if self.esta_vazia():
            self.inicio = novo
            self.fim = novo
        else:
            self.fim.proximo = novo
            self.fim = novo
        self._tamanho += 1

    def desenfileirar(self):
        """DEQUEUE - O(1): remove e retorna o dado do INICIO."""
        if self.esta_vazia():
            raise IndexError(f"Fila '{self.nome}' vazia")
        removido = self.inicio
        self.inicio = removido.proximo
        if self.inicio is None:
            self.fim = None
        self._tamanho -= 1
        return removido.dado

    def espiar(self):
        """PEEK - O(1): consulta o INICIO sem remover."""
        return None if self.esta_vazia() else self.inicio.dado

    # ---------- operacoes de reversao (usadas apenas pelo desfazer) ----------

    def restaurar_inicio(self, dado):
        """Reverte um desenfileirar - O(1): devolve o dado para o INICIO."""
        novo = NoFila(dado)
        novo.proximo = self.inicio
        self.inicio = novo
        if self.fim is None:
            self.fim = novo
        self._tamanho += 1

    def remover_ultimo(self):
        """Reverte um enfileirar - O(n): remove o no do FIM."""
        if self.esta_vazia():
            raise IndexError(f"Fila '{self.nome}' vazia")
        if self.inicio is self.fim:
            dado = self.inicio.dado
            self.inicio = self.fim = None
            self._tamanho = 0
            return dado
        atual = self.inicio
        while atual.proximo is not self.fim:   # percorre ate o penultimo
            atual = atual.proximo
        dado = self.fim.dado
        atual.proximo = None
        self.fim = atual
        self._tamanho -= 1
        return dado

    # ---------- consulta ----------

    def esta_vazia(self):
        return self._tamanho == 0

    def __len__(self):
        return self._tamanho

    def __iter__(self):
        """Percorre do INICIO ao FIM - O(n). Nao altera a fila."""
        atual = self.inicio
        while atual is not None:
            yield atual.dado
            atual = atual.proximo

    def para_lista(self):
        return [d for d in self]
