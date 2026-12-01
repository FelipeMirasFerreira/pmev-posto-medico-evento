"""
Lista Duplamente Encadeada com cursor.

Uso no sistema:
    LINHA DO TEMPO de cada ocorrencia (prontuario do atendimento):
    abertura -> chamada -> evolucoes -> desfecho.
    O medico navega para frente e para tras entre os registros (proximo /
    anterior) a partir de qualquer ponto. Navegacao bidirecional continua exige
    ponteiros "anterior" e "proximo" em cada no.

Implementacao:
    - Ponteiros CABECA (head), CAUDA (tail) e CURSOR (no atualmente exibido).
    - Cada no tem "anterior" e "proximo".

Complexidade:
    inserir_fim ............. O(1)  - acesso direto a CAUDA
    remover_fim ............. O(1)  - CAUDA.anterior ja aponta o novo fim
                                     (em lista simples seria O(n))
    avancar / voltar ........ O(1)  - segue um ponteiro
    ir_inicio / ir_fim ...... O(1)
    percorrer ............... O(n)
    Espaco .................. O(n)  - dois ponteiros por no
"""


class NoDuplo:
    __slots__ = ("dado", "anterior", "proximo")

    def __init__(self, dado):
        self.dado = dado
        self.anterior = None
        self.proximo = None


class ListaDuplamenteEncadeada:
    def __init__(self):
        self.cabeca = None
        self.cauda = None
        self.cursor = None
        self._tamanho = 0

    # ---------- insercao / remocao ----------

    def inserir_fim(self, dado):
        """O(1): encadeia o novo no apos a CAUDA."""
        novo = NoDuplo(dado)
        if self.cabeca is None:
            self.cabeca = self.cauda = novo
        else:
            novo.anterior = self.cauda
            self.cauda.proximo = novo
            self.cauda = novo
        self._tamanho += 1
        self.cursor = novo   # cursor acompanha o registro mais recente

    def remover_fim(self):
        """O(1): remove a CAUDA usando o ponteiro anterior."""
        if self.cauda is None:
            raise IndexError("Linha do tempo vazia")
        removido = self.cauda
        self.cauda = removido.anterior
        if self.cauda is None:
            self.cabeca = None
        else:
            self.cauda.proximo = None
        if self.cursor is removido:
            self.cursor = self.cauda
        self._tamanho -= 1
        return removido.dado

    # ---------- navegacao bidirecional ----------

    def avancar(self):
        """O(1): move o cursor para o PROXIMO no (se existir)."""
        if self.cursor is not None and self.cursor.proximo is not None:
            self.cursor = self.cursor.proximo
        return self.atual()

    def voltar(self):
        """O(1): move o cursor para o no ANTERIOR (se existir)."""
        if self.cursor is not None and self.cursor.anterior is not None:
            self.cursor = self.cursor.anterior
        return self.atual()

    def ir_inicio(self):
        self.cursor = self.cabeca
        return self.atual()

    def ir_fim(self):
        self.cursor = self.cauda
        return self.atual()

    def atual(self):
        return None if self.cursor is None else self.cursor.dado

    def tem_anterior(self):
        return self.cursor is not None and self.cursor.anterior is not None

    def tem_proximo(self):
        return self.cursor is not None and self.cursor.proximo is not None

    def posicao_cursor(self):
        """O(n): indice do cursor (usado apenas para exibicao)."""
        indice, atual = 0, self.cabeca
        while atual is not None:
            if atual is self.cursor:
                return indice
            indice += 1
            atual = atual.proximo
        return -1

    # ---------- consulta ----------

    def __len__(self):
        return self._tamanho

    def __iter__(self):
        """CABECA -> CAUDA."""
        atual = self.cabeca
        while atual is not None:
            yield atual.dado
            atual = atual.proximo

    def percorrer_reverso(self):
        """CAUDA -> CABECA (so possivel por ser duplamente encadeada)."""
        atual = self.cauda
        while atual is not None:
            yield atual.dado
            atual = atual.anterior

    def para_lista(self):
        return [d for d in self]
