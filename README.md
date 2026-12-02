# PMEV - Posto Médico de Evento

Sistema de gestão do posto médico de um evento de grande público (autódromo em dia de corrida): triagem por classificação de risco, fila de espera, ocupação de leitos, prontuário navegável, auditoria com desfazer e relatório ordenado.

Projeto Integrador da disciplina **Estruturas Lineares**, Universidade de Mogi das Cruzes (UMC), Prof. Leonardo Torres.

| | |
|---|---|
| **Integrantes** | Felipe Miras Ferreira, Antonio Ivo |
| **Linguagem** | Python 3.10+ |
| **Banco de dados** | SQLite (relacional) |
| **Interfaces** | Terminal (CLI) e web (Flask + HTML/CSS/JS) |
| **Dependência externa** | Flask (somente para a interface web) |

![Tela de operação: filas por classificação de risco, leitos, pilha de ações e linha do tempo](docs/operacao.png)

![Tela de relatório: ordenação manual com métricas e comparação entre algoritmos](docs/relatorio.png)

---

## 1. Problema

Num evento com dezenas de milhares de pessoas, o posto médico recebe ocorrências de público, staff, equipes e pilotos ao longo do dia. A operação precisa responder a quatro perguntas o tempo todo:

1. **Quem é o próximo a ser atendido?** O mais grave primeiro; entre pacientes de mesma gravidade, quem chegou primeiro.
2. **Há leito livre? Quem está em cada leito?** O número de leitos é fixo.
3. **O que aconteceu com este paciente, em ordem?** O médico precisa andar para frente e para trás no histórico do atendimento.
4. **Como corrigir um erro de registro?** A última ação lançada deve poder ser desfeita sem corromper o restante.

Cada pergunta corresponde a uma estrutura linear escolhida por necessidade técnica, não por estética.

---

## 2. Mapa de estruturas

| Necessidade do posto | Estrutura | Regra | Arquivo |
|---|---|---|---|
| Espera por classificação de risco | **Fila encadeada** (5 instâncias) | FIFO | `app/estruturas/fila.py` |
| Desfazer a última ação / auditoria | **Pilha encadeada** | LIFO | `app/estruturas/pilha.py` |
| Prontuário navegável do atendimento | **Lista duplamente encadeada** com cursor | Bidirecional | `app/estruturas/lista_dupla.py` |
| Leitos físicos do posto | **Vetor estático** de capacidade fixa | Acesso por índice | `app/estruturas/vetor.py` |

Todas as estruturas foram implementadas à mão, com nós e ponteiros próprios. Nenhuma usa `list`, `deque` ou `queue` do Python para guardar os elementos (o Vetor usa uma área pré-alocada de tamanho fixo, que é a definição de vetor).

```mermaid
flowchart LR
    R[Registrar] -->|enfileirar O1| F[(5 Filas FIFO<br/>Manchester)]
    F -->|desenfileirar O1| L[[Vetor de leitos]]
    L -->|evoluir O1| T[Lista dupla<br/>linha do tempo]
    L -->|finalizar O1| S[Saída: alta, remoção...]
    R & F & T & S -.->|empilhar O1| P[(Pilha de ações)]
    P -.->|desempilhar O1<br/>desfazer| R
```

### 2.1 Fila (FIFO) - espera por classificação de risco

**Onde:** uma Fila por nível do Protocolo de Manchester (Vermelho, Laranja, Amarelo, Verde, Azul).

**Por que é necessidade técnica:** dentro do mesmo nível de risco, a ordem de atendimento é obrigatoriamente a ordem de chegada. Uma lista comum permitiria "furar a fila"; a Fila só expõe inserção no fim e remoção no início.

**Por que 5 filas e não uma fila de prioridade (heap):** são apenas 5 níveis fixos. A chamada percorre as filas da mais grave para a menos grave: custo O(k) com k = 5, ou seja, constante. Um heap custaria O(log n) por operação e não garantiria a ordem de chegada entre iguais sem um campo extra de desempate.

**Implementação:** lista simplesmente encadeada com ponteiros `inicio` (head) e `fim` (tail).

| Operação | Complexidade | Justificativa |
|---|---|---|
| `enfileirar` | O(1) | acesso direto ao ponteiro `fim` |
| `desenfileirar` | O(1) | acesso direto ao ponteiro `inicio` |
| `espiar` | O(1) | leitura do `inicio` |
| `restaurar_inicio` (só desfazer) | O(1) | reverte um desenfileirar |
| `remover_ultimo` (só desfazer) | O(n) | lista simples não tem ponteiro "anterior"; percorre até o penúltimo |
| Espaço | O(n) | um nó por paciente |

> O custo O(n) do `remover_ultimo` foi aceito de propósito: ele só ocorre ao desfazer um registro, uma operação rara. Tornar a fila duplamente encadeada só para isso dobraria os ponteiros de todos os nós.

### 2.2 Pilha (LIFO) - auditoria e desfazer

**Onde:** toda ação que altera o estado (registrar, chamar, evoluir, finalizar) é empilhada com os dados necessários para revertê-la.

**Por que é necessidade técnica:** reverter ações fora de ordem corrompe o sistema. Exemplo: desfazer o *registro* de um paciente que já foi *chamado* deixaria um leito ocupado por uma ocorrência inexistente. A regra LIFO garante que, ao desfazer a ação do topo, todas as estruturas estão exatamente no estado que aquela ação deixou.

| Operação | Complexidade |
|---|---|
| `empilhar` (push) | O(1) |
| `desempilhar` (pop) | O(1) |
| `espiar` (peek) | O(1) |
| Espaço | O(n) |

**Como cada ação é revertida:**

| Ação no topo | Reversão |
|---|---|
| REGISTRAR | remove o paciente do fim da fila e apaga a ocorrência |
| CHAMAR | libera o leito e devolve o paciente ao **início** da fila |
| EVOLUIR | remove o último nó da linha do tempo |
| FINALIZAR | reocupa o mesmo leito e remove o nó de desfecho |

### 2.3 Lista duplamente encadeada - linha do tempo do atendimento

**Onde:** cada ocorrência tem sua linha do tempo: abertura, chamada, evoluções, medicações, exames e desfecho.

**Por que é necessidade técnica:** o médico navega a partir de qualquer registro para o anterior **e** para o próximo. Numa lista simples, voltar um nó custa O(n) (é preciso recomeçar da cabeça). Com ponteiros `anterior` e `proximo` em cada nó, os dois sentidos custam O(1). O mesmo ponteiro `anterior` torna `remover_fim` O(1), usado pelo desfazer.

| Operação | Complexidade |
|---|---|
| `inserir_fim` | O(1) |
| `remover_fim` | O(1) (seria O(n) em lista simples) |
| `avancar` / `voltar` | O(1) |
| `ir_inicio` / `ir_fim` | O(1) |
| percurso completo / reverso | O(n) |
| Espaço | O(n), dois ponteiros por nó |

### 2.4 Vetor estático - leitos

**Onde:** os leitos do posto (padrão: 4). Cada posição do vetor é um leito físico.

**Por que é necessidade técnica:** a capacidade do posto é fixa e cada leito tem um número. Acesso por índice é O(1). Um vetor não cresce, o que reproduz a restrição física: com todos os leitos ocupados, o sistema recusa a chamada.

| Operação | Complexidade |
|---|---|
| `obter` / `definir` / `liberar` | O(1) |
| `primeira_posicao_livre` | O(n), n = número de leitos (pequeno e fixo) |
| Espaço | O(capacidade) |

### 2.5 Estrutura auxiliar

`self.ocorrencias` é um dicionário `id -> dados` usado apenas como índice de busca O(1) por número da ocorrência. Ele não participa de nenhuma regra de ordem (FIFO, LIFO ou navegação), que ficam exclusivamente nas estruturas acima.

---

## 3. Ordenação

O relatório busca os registros no banco **sem `ORDER BY`** e os ordena na aplicação com um algoritmo implementado manualmente. Não há `sorted()` nem `.sort()` no código da aplicação (só nos testes, como gabarito).

Arquivo: `app/algoritmos/ordenacao.py`

| Algoritmo | Melhor | Médio | Pior | Espaço extra | Estável |
|---|---|---|---|---|---|
| **Merge Sort** (padrão) | O(n log n) | O(n log n) | O(n log n) | O(n) | Sim |
| Insertion Sort | O(n) | O(n²) | O(n²) | O(1) | Sim |
| Quick Sort (pivô central) | O(n log n) | O(n log n) | O(n²) | O(log n) | Não |

**Por que o Merge Sort é o padrão:**

1. **Previsível:** O(n log n) em qualquer cenário. O relatório não pode ficar lento no pior caso.
2. **Estável:** pacientes com a mesma chave mantêm a ordem anterior. Isso importa numa fila de atendimento.
3. O custo O(n) de memória extra é aceitável: o volume de um dia de evento é de centenas a poucos milhares de registros.

Insertion Sort e Quick Sort estão implementados para comparação na apresentação.

**Chaves de ordenação disponíveis:** prioridade (risco, depois chegada), horário de entrada, tempo de espera, nome (sem acentos e sem diferenciar maiúsculas), idade e setor. Chaves compostas usam tuplas, que deixam o critério de desempate explícito.

**Métricas:** cada execução conta **comparações** e **movimentações**, exibidas no relatório para comprovar a complexidade na prática.

### 3.1 Resultado empírico (comparações)

Gerado por `PostoMedico.benchmark()` (semente fixa, reproduzível):

| n | Cenário | Merge Sort | Insertion Sort | Quick Sort |
|---:|---|---:|---:|---:|
| 1.000 | aleatório | 8.684 | 244.965 | 10.979 |
| 1.000 | já ordenado | 4.932 | **999** | 8.007 |
| 1.000 | ordem inversa | 5.069 | **499.496** | 8.412 |
| 2.000 | aleatório | 19.408 | 986.805 | 24.276 |
| 2.000 | ordem inversa | 11.125 | **1.998.999** | 18.835 |

Leitura: ao dobrar n de 1.000 para 2.000, o Insertion Sort no pior caso quadruplica (n²: 499.496 para 1.998.999 = n(n-1)/2), enquanto o Merge Sort pouco mais que dobra (n log n). No melhor caso (já ordenado), o Insertion faz exatamente n - 1 comparações: O(n).

---

## 4. Persistência

**Modelo:** relacional (SQLite). Arquivo do banco: `data/posto_medico.db`. Schema: `app/database/schema.sql`.

```
ocorrencias (id PK, nome, idade, perfil, setor, queixa, classificacao,
             status, leito, desfecho, hora_entrada, hora_chamada, hora_saida)
eventos     (id PK, ocorrencia_id FK -> ocorrencias ON DELETE CASCADE,
             tipo, descricao, hora)                       -- nós da lista dupla
acoes       (id PK, tipo, dados JSON, hora)               -- pilha persistida
```

**Por que relacional:** ocorrências e eventos têm relação 1:N com integridade referencial (apagar uma ocorrência apaga sua linha do tempo via `CASCADE`). Os campos de status, classificação e desfecho são validados por `CHECK` no próprio banco. SQLite foi escolhido por não exigir servidor: o banco é um arquivo e o projeto roda em qualquer máquina.

**Reconstrução das estruturas ao iniciar:** as estruturas vivem em memória; o banco é a fonte de verdade. Ao abrir o sistema:

1. lê todas as tabelas (sem `ORDER BY`);
2. ordena cada conjunto pelo `id` (AUTOINCREMENT, monotônico) com **Merge Sort**: O(n log n);
3. reenfileira quem está `AGUARDANDO`, recoloca nos leitos quem está `EM_ATENDIMENTO`, reencadeia os eventos de cada ocorrência e reempilha as ações.

O sistema pode ser fechado e reaberto sem perder filas, leitos, prontuários nem o histórico de desfazer.

**Consistência:** toda operação grava no banco dentro de uma transação (`COMMIT` ou `ROLLBACK`) e só depois altera a memória. Se o banco falhar, as estruturas não mudam.

---

## 5. Arquitetura

```
pmev/
├── app/
│   ├── estruturas/        Fila, Pilha, Lista Dupla, Vetor (implementação manual)
│   ├── algoritmos/        Merge, Insertion e Quick Sort com métricas
│   ├── database/          schema.sql + Repositorio (somente SQL)
│   ├── servicos/          PostoMedico: regras de negócio, orquestra estruturas + banco
│   └── web/               API Flask + front-end (templates/ e static/)
├── tests/                 20 testes (estruturas, ordenação, integração com banco)
├── cli.py                 interface de terminal (demonstração obrigatória)
├── web.py                 servidor da interface web (ponto extra)
├── seed.py                cria o banco com um cenário de demonstração
└── requirements.txt
```

Camadas: **CLI e Web** chamam apenas o **serviço** `PostoMedico`, que usa as **estruturas**, os **algoritmos** e o **repositório**. As duas interfaces executam exatamente a mesma regra de negócio.

---

## 6. Como executar

Pré-requisito: Python 3.10 ou superior.

```bash
git clone <url-do-repositorio>
cd pmev

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt

python seed.py              # cria data/posto_medico.db com dados de exemplo
                            # (python seed.py --vazio para começar sem dados)
```

**Atalho no Windows:** dê dois cliques em `iniciar.bat`. Ele cria o ambiente virtual, instala o Flask, cria o banco de demonstração (se ainda não existir), roda os testes e abre a interface web no navegador.

**Terminal (CLI):**

```bash
python cli.py
```

**Interface web:**

```bash
python web.py               # abre em http://127.0.0.1:5000
```

CLI e web usam o mesmo banco. Uma ação feita no terminal aparece na web ao atualizar a página.

**Testes:**

```bash
python -m unittest -v
```

---

## 7. Roteiro da demonstração

| Passo | Ação | Estrutura acionada | O que mostrar |
|---|---|---|---|
| 1 | `python seed.py` e abrir CLI/web | carga do banco | estruturas reconstruídas sem `ORDER BY` |
| 2 | Registrar paciente Verde | Fila: `enfileirar` | entra no **fim** da faixa verde, O(1) |
| 3 | Registrar paciente Vermelho | Fila: `enfileirar` | chegou por último, mas está em outra faixa |
| 4 | Chamar próximo | Fila: `desenfileirar` + Vetor: `definir` | o Vermelho é chamado primeiro; ocupa o primeiro leito livre |
| 5 | Registrar evolução e medicação | Lista dupla: `inserir_fim` | nós encadeados nos dois sentidos |
| 6 | Navegar na linha do tempo | Lista dupla: `voltar`/`avancar` | cursor anda O(1) em ambos os sentidos; nulo nas pontas |
| 7 | Finalizar atendimento | Vetor: `liberar` | leito volta a ficar livre |
| 8 | Desfazer duas vezes | Pilha: `desempilhar` | finalização e evolução revertidas na ordem inversa |
| 9 | Fechar e reabrir o sistema | persistência | filas, leitos e pilha voltam iguais |
| 10 | Relatório por prioridade com os 3 algoritmos | ordenação manual | mesma saída, contagens de comparações diferentes |
| 11 | Benchmark em ordem inversa | ordenação | curva O(n²) do Insertion contra O(n log n) do Merge |

---

## 8. Perguntas prováveis e respostas

**Por que não usar uma `list` do Python como fila?**
`list.pop(0)` é O(n): todos os elementos são deslocados. Na fila encadeada, remover do início é O(1).

**Por que cinco filas em vez de ordenar a fila toda por prioridade?**
Ordenar a cada chegada custaria no mínimo O(n log n). Com cinco filas, inserir é O(1) e escolher o próximo é O(5) = O(1).

**Por que a linha do tempo é duplamente encadeada?**
A navegação é nos dois sentidos. Voltar um nó numa lista simples é O(n); na dupla, O(1). O custo é um ponteiro a mais por nó (espaço ainda O(n)).

**O que acontece se desfazer uma ação fora de ordem?**
Não é possível: a pilha só expõe o topo. É essa restrição que garante a consistência.

**Por que o Merge Sort e não o Quick Sort, que costuma ser mais rápido?**
O Quick Sort tem pior caso O(n²) e não é estável. O Merge Sort é O(n log n) em todos os casos e preserva a ordem de chegada entre registros com a mesma chave.

**Quando o Insertion Sort seria a melhor escolha?**
Com dados quase ordenados ou n muito pequeno: no melhor caso ele é O(n) e não usa memória extra.

**Qual a complexidade de abrir o sistema?**
O(n log n), dominada pela ordenação por `id` das três tabelas.

---

## 9. Limitações conhecidas

- Uso local por um posto: não há autenticação nem controle de acesso concorrente entre várias máquinas.
- O servidor Flask usado é o de desenvolvimento, adequado para demonstração.
- O benchmark é limitado a n ≤ 5.000 para não travar a apresentação com o Insertion Sort.
