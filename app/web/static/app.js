/* =====================================================================
   PMEV - interface web
   Responsabilidade: desenhar o estado das estruturas e enviar operacoes
   para a API. Toda regra de negocio e toda estrutura de dados ficam no
   servidor (app/servicos e app/estruturas). Este arquivo so renderiza.
   ===================================================================== */

"use strict";

// ----------------------------- constantes -----------------------------

const NOME_RISCO = { VERMELHO: "Vermelho", LARANJA: "Laranja", AMARELO: "Amarelo", VERDE: "Verde", AZUL: "Azul" };
const NOME_STATUS = { AGUARDANDO: "Aguardando", EM_ATENDIMENTO: "Em atendimento", FINALIZADA: "Finalizada" };
const NOME_PERFIL = { PUBLICO: "Público", STAFF: "Staff", EQUIPE: "Equipe", PILOTO: "Piloto", IMPRENSA: "Imprensa" };
const NOME_TIPO = { ABERTURA: "Abertura", CHAMADA: "Chamada", EVOLUCAO: "Evolução", MEDICACAO: "Medicação", EXAME: "Exame", DESFECHO: "Desfecho" };
const NOME_ACAO = { REGISTRAR: "Registro", CHAMAR: "Chamada", EVOLUIR: "Evolução", FINALIZAR: "Finalização" };
const NOME_ALGORITMO = { merge_sort: "Merge Sort", insertion_sort: "Insertion Sort", quick_sort: "Quick Sort" };
const COR_SERIE = { merge_sort: "var(--serie-1)", insertion_sort: "var(--serie-2)", quick_sort: "var(--serie-3)" };
const ATUALIZACAO_MS = 15000;   // recalcula tempos de espera periodicamente

const estadoUI = {
  ocorrenciaSelecionada: null,  // id exibido na linha do tempo
  destacar: null,               // id do no recem-alterado
  bench: null,                  // ultimo resultado do benchmark
};

// ------------------------------ utilitarios ------------------------------

const $ = (sel) => document.querySelector(sel);

function esc(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const hora = (iso) => (iso ? iso.slice(11, 16) : "-");
const minutos = (m) => (m < 60 ? `${Math.round(m)} min` : `${Math.floor(m / 60)} h ${Math.round(m % 60)} min`);
const milhar = (n) => n.toLocaleString("pt-BR");

/** Chamada HTTP unica. Erro de regra (400) vira excecao com a mensagem do servidor. */
async function api(metodo, url, corpo) {
  const resp = await fetch(url, {
    method: metodo,
    headers: corpo ? { "Content-Type": "application/json" } : {},
    body: corpo ? JSON.stringify(corpo) : undefined,
  });
  const dados = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(dados.erro || `Falha na requisição (${resp.status})`);
  return dados;
}

function avisar(texto, detalhe = "", erro = false) {
  const el = document.createElement("div");
  el.className = "aviso" + (erro ? " erro" : "");
  el.innerHTML = `${esc(texto)}${detalhe ? `<small>${esc(detalhe)}</small>` : ""}`;
  $("#avisos").append(el);
  setTimeout(() => el.remove(), erro ? 6000 : 4000);
}

/** Executa uma operacao, mostra o resultado e redesenha tudo. */
async function operar(promessa, mensagem) {
  try {
    const r = await promessa;
    avisar(mensagem(r), r.operacao || "");
    await atualizar();
    return r;
  } catch (e) {
    avisar(e.message, "", true);
    return null;
  }
}

// =====================================================================
// ESTADO GERAL
// =====================================================================

async function atualizar() {
  const estado = await api("GET", "/api/estado");
  desenharPlacar(estado);
  desenharFilas(estado);
  desenharLeitos(estado);
  desenharPilha(estado);
  await preencherSeletor();
  if (estadoUI.ocorrenciaSelecionada) await carregarLinha("atual", false);
  estadoUI.destacar = null;
}

function desenharPlacar(e) {
  const filaTotal = e.contagem.AGUARDANDO;
  $("#placar").innerHTML = `
    <div><strong>${filaTotal}</strong><span>aguardando</span></div>
    <div><strong>${e.leitos_ocupados}/${e.leitos.length}</strong><span>leitos ocupados</span></div>
    <div><strong>${e.contagem.FINALIZADA}</strong><span>finalizadas</span></div>
    <div><strong>${e.pilha.length}</strong><span>ações para desfazer</span></div>`;
  $("#btn-desfazer").disabled = e.pilha.length === 0;
  $("#btn-chamar").disabled = filaTotal === 0 || e.leitos_ocupados === e.leitos.length;
}

// ---------------------------- FILAS (FIFO) ----------------------------
// Desenho: [faixa] [inicio] -> no -> no -> no <- [fim]

function desenharFilas(e) {
  const html = e.classificacoes.map((c) => {
    const fila = e.filas[c];
    const alvo = e.tempo_alvo_min[c];
    const nos = fila.map((o, i) => `
        ${i > 0 ? '<span class="seta" aria-hidden="true"></span>' : ""}
        <button class="no ${o.fora_do_alvo ? "atrasado" : ""} ${estadoUI.destacar === o.id ? "novo" : ""}"
                data-c="${c}" data-oc="${o.id}"
                title="${esc(o.queixa)} - ${esc(o.setor)}">
          <span class="no-id">#${o.id}</span>
          <span class="no-nome">${esc(o.nome)}</span>
          <span class="no-espera">${minutos(o.espera_min)} de espera</span>
        </button>`).join("");
    const trilho = fila.length
      ? `<span class="ponteiro">início</span><span class="seta" aria-hidden="true"></span>${nos}
         <span class="seta" aria-hidden="true" style="transform:scaleX(-1)"></span><span class="ponteiro">fim</span>`
      : `<span class="ponteiro">início = fim = nulo</span><span class="pista-vazia">Fila vazia</span>`;
    return `
      <div class="pista" data-c="${c}">
        <div class="pista-rotulo">
          <b>${NOME_RISCO[c]}</b>
          <small>${fila.length} na fila, alvo ${alvo === 0 ? "imediato" : alvo + " min"}</small>
        </div>
        <div class="pista-trilho">${trilho}</div>
      </div>`;
  }).join("");
  $("#filas").innerHTML = html;
}

// ---------------------------- LEITOS (Vetor) ----------------------------

function desenharLeitos(e) {
  $("#leitos").innerHTML = e.leitos.map((l) => {
    const o = l.ocorrencia;
    if (!o) {
      return `<div class="celula"><span class="celula-indice">[${l.indice}] Leito ${l.numero}</span>
              <span class="celula-livre">Livre</span></div>`;
    }
    return `<button class="celula ${estadoUI.destacar === o.id ? "novo" : ""}" data-c="${o.classificacao}" data-oc="${o.id}">
              <span class="celula-indice">[${l.indice}] Leito ${l.numero}</span>
              <b>#${o.id} ${esc(o.nome)}</b>
              <small>${NOME_RISCO[o.classificacao]}, desde ${hora(o.hora_chamada)}</small>
            </button>`;
  }).join("");
}

// ----------------------------- PILHA (LIFO) -----------------------------

function desenharPilha(e) {
  const pilha = e.pilha;   // indice 0 = topo
  if (!pilha.length) {
    $("#pilha").innerHTML = '<li class="pilha-vazia">Pilha vazia. Nada para desfazer.</li>';
    return;
  }
  $("#pilha").innerHTML = pilha.map((a, i) => `
    <li ${i === 0 ? 'aria-label="Topo da pilha"' : ""}>
      <span class="acao-tipo">${i === 0 ? "Topo: " : ""}${NOME_ACAO[a.tipo] || a.tipo}</span>
      <span class="acao-alvo">#${a.dados.ocorrencia_id} ${esc(a.dados.nome || "")}</span>
      <time>${hora(a.hora)}</time>
    </li>`).join("");
}

// =====================================================================
// LINHA DO TEMPO (Lista Duplamente Encadeada)
// =====================================================================

async function preencherSeletor() {
  // lista todas as ocorrencias ordenadas por entrada (mais recente primeiro) via Merge Sort
  const r = await api("GET", "/api/relatorio?chave=hora_entrada&algoritmo=merge_sort&ordem=desc");
  const sel = $("#sel-ocorrencia");
  const ids = new Set(r.registros.map((o) => o.id));
  if (estadoUI.ocorrenciaSelecionada && !ids.has(estadoUI.ocorrenciaSelecionada)) {
    estadoUI.ocorrenciaSelecionada = null;   // ocorrencia removida por um desfazer
    $("#linha").className = "linha-vazia";
    $("#linha").textContent = "A ocorrência exibida foi removida. Selecione outra.";
  }
  sel.innerHTML = '<option value="">Escolha uma ocorrência</option>' + r.registros.map((o) =>
    `<option value="${o.id}" ${o.id === estadoUI.ocorrenciaSelecionada ? "selected" : ""}>
       #${o.id} ${esc(o.nome)} (${NOME_STATUS[o.status]})</option>`).join("");
}

function selecionarOcorrencia(id) {
  estadoUI.ocorrenciaSelecionada = Number(id);
  $("#sel-ocorrencia").value = String(id);
  carregarLinha("fim", true);
}

async function carregarLinha(direcao, rolar) {
  const id = estadoUI.ocorrenciaSelecionada;
  if (!id) return;
  try {
    const info = await api("GET", `/api/ocorrencias/${id}/linha-do-tempo?direcao=${direcao}`);
    desenharLinha(info);
    if (rolar) $(".painel-linha").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    avisar(e.message, "", true);
  }
}

function desenharLinha(info) {
  const o = info.ocorrencia;
  const cont = $("#linha");
  cont.className = "";

  // NULL <- [no] <=> [no] <=> [no] -> NULL
  const nos = info.nos.map((n, i) => `
      ${i > 0 ? '<span class="elo" aria-hidden="true"><span></span><span></span></span>' : ""}
      <button class="no-tempo ${i === info.cursor ? "cursor" : ""}" data-indice="${i}"
              aria-current="${i === info.cursor ? "step" : "false"}">
        <time>${hora(n.hora)}</time>
        <span>${NOME_TIPO[n.tipo] || n.tipo}</span>
      </button>`).join("");

  const atual = info.atual;
  const emAtendimento = o.status === "EM_ATENDIMENTO";

  cont.innerHTML = `
    <div class="linha-cab">
      <h3>#${o.id} ${esc(o.nome)}, ${o.idade} anos</h3>
      <span class="chip-risco" data-c="${o.classificacao}">${NOME_RISCO[o.classificacao]}</span>
      <span class="chip-status">${NOME_STATUS[o.status]}${o.leito !== null ? `, leito ${o.leito + 1}` : ""}</span>
      <span class="painel-nota" style="margin:0">${NOME_PERFIL[o.perfil]}, ${esc(o.setor)}</span>
    </div>

    <div class="encadeamento" aria-label="Nós da linha do tempo">
      <span class="no-nulo">nulo</span><span class="seta" style="transform:scaleX(-1)" aria-hidden="true"></span>
      ${nos}
      <span class="seta" aria-hidden="true"></span><span class="no-nulo">nulo</span>
    </div>

    <div class="navegacao">
      <button class="btn btn-peq" data-nav="inicio" ${info.tem_anterior ? "" : "disabled"}>Ir para a cabeça</button>
      <button class="btn btn-peq" data-nav="anterior" ${info.tem_anterior ? "" : "disabled"}>Anterior</button>
      <button class="btn btn-peq" data-nav="proximo" ${info.tem_proximo ? "" : "disabled"}>Próximo</button>
      <button class="btn btn-peq" data-nav="fim" ${info.tem_proximo ? "" : "disabled"}>Ir para a cauda</button>
    </div>

    <div class="detalhe-no">
      <strong>${NOME_TIPO[atual.tipo] || atual.tipo} às ${hora(atual.hora)}</strong>
      <p>${esc(atual.descricao)}</p>
      <div class="detalhe-ponteiros">
        Cursor no nó ${info.cursor + 1} de ${info.tamanho}.
        Anterior: ${info.tem_anterior ? "nó " + info.cursor : "nulo"}.
        Próximo: ${info.tem_proximo ? "nó " + (info.cursor + 2) : "nulo"}.
      </div>
    </div>

    ${emAtendimento ? `
    <div class="acoes-atendimento">
      <form id="form-evolucao">
        <h4>Novo registro no prontuário</h4>
        <div class="linha-form">
          <select name="tipo" aria-label="Tipo de registro">
            <option value="EVOLUCAO">Evolução</option>
            <option value="MEDICACAO">Medicação</option>
            <option value="EXAME">Exame</option>
          </select>
          <input name="descricao" required maxlength="200" placeholder="Ex.: PA 13x8, paciente estável" aria-label="Descrição">
        </div>
        <div><button class="btn btn-forte" type="submit">Adicionar ao fim da linha</button></div>
      </form>
      <form id="form-finalizar">
        <h4>Encerrar atendimento</h4>
        <div class="linha-form">
          <select name="desfecho" aria-label="Desfecho">
            <option value="ALTA">Alta</option>
            <option value="REMOCAO">Remoção hospitalar</option>
            <option value="RECUSA">Recusa de atendimento</option>
            <option value="OBITO">Óbito</option>
          </select>
          <input name="observacao" maxlength="200" placeholder="Observação (opcional)" aria-label="Observação">
        </div>
        <div><button class="btn" type="submit">Finalizar e liberar leito</button></div>
      </form>
    </div>` : ""}`;

  const noCursor = cont.querySelector(".no-tempo.cursor");
  if (noCursor) noCursor.scrollIntoView({ block: "nearest", inline: "center" });
}

// =====================================================================
// RELATORIO (ordenacao manual no servidor)
// =====================================================================

async function gerarRelatorio() {
  const params = new URLSearchParams(new FormData($("#form-relatorio")));
  try {
    const r = await api("GET", `/api/relatorio?${params}`);
    const m = r.metricas, cx = r.complexidade;
    $("#metricas").innerHTML = `
      <div><strong>${NOME_ALGORITMO[m.algoritmo]}</strong><span>algoritmo</span></div>
      <div><strong>${r.total}</strong><span>registros (n)</span></div>
      <div><strong>${milhar(m.comparacoes)}</strong><span>comparações</span></div>
      <div><strong>${milhar(m.movimentacoes)}</strong><span>movimentações</span></div>
      <div><strong>${m.tempo_ms.toLocaleString("pt-BR")} ms</strong><span>tempo de ordenação</span></div>
      <div><strong>${cx.medio}</strong><span>caso médio (pior ${cx.pior})</span></div>
      <div><strong>${cx.espaco}</strong><span>espaço extra, ${cx.estavel ? "estável" : "não estável"}</span></div>`;
    $("#tabela-relatorio tbody").innerHTML = r.registros.map((o) => `
      <tr data-oc="${o.id}">
        <td>${o.id}</td>
        <td data-c="${o.classificacao}"><span class="marca-risco"></span>${NOME_RISCO[o.classificacao]}</td>
        <td>${esc(o.nome)}</td>
        <td class="num">${o.idade}</td>
        <td>${NOME_PERFIL[o.perfil]}</td>
        <td>${esc(o.setor)}</td>
        <td>${hora(o.hora_entrada)}</td>
        <td class="num ${o.fora_do_alvo ? "fora-alvo" : ""}">${minutos(o.espera_min)}</td>
        <td>${NOME_STATUS[o.status]}</td>
      </tr>`).join("") || '<tr><td colspan="9">Nenhuma ocorrência nessa situação.</td></tr>';
  } catch (e) {
    avisar(e.message, "", true);
  }
}

// =====================================================================
// BENCHMARK - grafico de linhas (comparacoes x n), uma serie por algoritmo
// =====================================================================

async function executarBenchmark() {
  const n = new FormData($("#form-bench")).get("n");
  const botao = $("#form-bench button");
  botao.disabled = true;
  botao.textContent = "Executando...";
  try {
    estadoUI.bench = await api("GET", `/api/benchmark?n=${encodeURIComponent(n)}`);
    desenharBenchmark();
  } catch (e) {
    avisar(e.message, "", true);
  } finally {
    botao.disabled = false;
    botao.textContent = "Executar";
  }
}

function desenharBenchmark() {
  if (!estadoUI.bench) return;
  const cenario = new FormData($("#form-bench")).get("cenario");
  const dados = estadoUI.bench.filter((r) => r.cenario === cenario);
  const tamanhos = [...new Set(dados.map((r) => r.n))];
  const algoritmos = ["merge_sort", "insertion_sort", "quick_sort"];
  const serie = (a) => tamanhos.map((n) => dados.find((r) => r.n === n && r.algoritmo === a));

  // geometria e escala (linear ou logaritmica)
  const log = new FormData($("#form-bench")).get("escala") === "log";
  const L = 960, A = 360, m = { t: 16, r: 130, b: 44, l: 84 };
  const maxN = Math.max(...tamanhos), maxBruto = Math.max(1, ...dados.map((r) => r.comparacoes));
  const passoBase = 10 ** Math.floor(Math.log10(maxBruto));
  const passo = [1, 2, 2.5, 5, 10].map((f) => f * passoBase / 2).find((p) => maxBruto / p <= 5);
  const maxY = log ? 10 ** Math.ceil(Math.log10(maxBruto)) : Math.ceil(maxBruto / passo) * passo;
  const minBruto = Math.max(1, Math.min(...dados.map((r) => r.comparacoes)));
  const minExp = log ? Math.floor(Math.log10(minBruto)) : 0;   // eixo log comeca na potencia de 10 abaixo do menor valor
  const altura = A - m.t - m.b;
  const x = (n) => m.l + (n / maxN) * (L - m.l - m.r);
  const y = log
    ? (v) => A - m.b - ((Math.log10(Math.max(1, v)) - minExp) / (Math.log10(maxY) - minExp || 1)) * altura
    : (v) => A - m.b - (v / maxY) * altura;
  const marcasY = log
    ? Array.from({ length: Math.log10(maxY) - minExp + 1 }, (_, i) => 10 ** (minExp + i))
    : Array.from({ length: Math.round(maxY / passo) + 1 }, (_, i) => i * passo);

  const grade = marcasY.map((v) => `
    <g class="grade"><line x1="${m.l}" x2="${L - m.r}" y1="${y(v)}" y2="${y(v)}"/></g>
    <g class="eixo"><text x="${m.l - 8}" y="${y(v) + 4}" text-anchor="end">${milhar(v)}</text></g>`).join("");
  const eixoX = tamanhos.map((n) => `
    <g class="eixo"><text x="${x(n)}" y="${A - m.b + 18}" text-anchor="middle">${n}</text></g>`).join("");

  // rotulos diretos no fim de cada linha, afastados para nao colidir
  const finais = algoritmos.map((a) => ({ a, y: y(serie(a).at(-1).comparacoes) }))
    .sort((p, q) => p.y - q.y);
  for (let i = 1; i < finais.length; i++) {
    if (finais[i].y - finais[i - 1].y < 15) finais[i].y = finais[i - 1].y + 15;
  }
  const rotulos = Object.fromEntries(finais.map((f) => [f.a, f.y]));

  const linhas = algoritmos.map((a) => {
    const pts = serie(a).map((r) => `${x(r.n)},${y(r.comparacoes)}`).join(" ");
    const pontos = serie(a).map((r) =>
      `<circle cx="${x(r.n)}" cy="${y(r.comparacoes)}" r="4" fill="${COR_SERIE[a]}" stroke="var(--papel)" stroke-width="2"/>`).join("");
    return `<polyline class="linha-serie" points="${pts}" style="stroke:${COR_SERIE[a]}"/>${pontos}
            <text class="rotulo-serie" x="${L - m.r + 26}" y="${rotulos[a] + 4}">${NOME_ALGORITMO[a]}</text>`;
  }).join("");

  $("#grafico").innerHTML = `
    <div class="legenda">${algoritmos.map((a) => `<span style="--cor:${COR_SERIE[a]}">${NOME_ALGORITMO[a]}</span>`).join("")}</div>
    <svg viewBox="0 0 ${L} ${A}" role="img" aria-label="Comparações por tamanho de entrada, cenário ${cenario}, escala ${log ? "logarítmica" : "linear"}">
      ${grade}${eixoX}
      <g class="eixo"><text x="${(L - m.r + m.l) / 2}" y="${A - 4}" text-anchor="middle">tamanho da entrada (n)</text></g>
      <line id="mira" y1="${m.t}" y2="${A - m.b}" stroke="var(--linha-forte)" visibility="hidden"/>
      ${linhas}
      <rect id="area-mira" x="${m.l}" y="${m.t}" width="${L - m.l - m.r}" height="${A - m.t - m.b}" fill="transparent"/>
    </svg>
    <div class="dica" id="dica" hidden></div>`;

  // camada de hover: mira vertical no n mais proximo + dica com os tres valores
  const svg = $("#grafico svg"), mira = $("#mira"), dica = $("#dica");
  $("#area-mira").addEventListener("mousemove", (ev) => {
    const caixa = svg.getBoundingClientRect();
    const px = ((ev.clientX - caixa.left) / caixa.width) * L;
    const n = tamanhos.reduce((melhor, t) => (Math.abs(x(t) - px) < Math.abs(x(melhor) - px) ? t : melhor));
    mira.setAttribute("x1", x(n)); mira.setAttribute("x2", x(n)); mira.setAttribute("visibility", "visible");
    dica.hidden = false;
    dica.style.left = `${(x(n) / L) * caixa.width}px`;
    dica.style.top = `${(m.t / A) * caixa.height + 40}px`;
    dica.innerHTML = `n = ${n}<br>` + algoritmos.map((a) =>
      `${NOME_ALGORITMO[a]}: ${milhar(dados.find((r) => r.n === n && r.algoritmo === a).comparacoes)}`).join("<br>");
  });
  $("#area-mira").addEventListener("mouseleave", () => { dica.hidden = true; mira.setAttribute("visibility", "hidden"); });

  // tabela equivalente (acessibilidade e leitura exata dos valores)
  $("#tabela-bench thead").innerHTML = `<tr><th class="num">n</th>${algoritmos.map((a) =>
    `<th class="num">${NOME_ALGORITMO[a]}: comparações</th><th class="num">tempo</th>`).join("")}</tr>`;
  $("#tabela-bench tbody").innerHTML = tamanhos.map((n) => `<tr><td class="num">${n}</td>${algoritmos.map((a) => {
    const r = dados.find((d) => d.n === n && d.algoritmo === a);
    return `<td class="num">${milhar(r.comparacoes)}</td><td class="num">${r.tempo_ms.toLocaleString("pt-BR")} ms</td>`;
  }).join("")}</tr>`).join("");
}

// =====================================================================
// EVENTOS
// =====================================================================

function trocarView(nome) {
  document.querySelectorAll(".aba").forEach((b) => {
    const ativa = b.dataset.view === nome;
    b.classList.toggle("ativa", ativa);
    b.toggleAttribute("aria-current", ativa);
    if (ativa) b.setAttribute("aria-current", "page");
  });
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== `view-${nome}`; });
  if (nome === "relatorio") {
    gerarRelatorio();
    if (!estadoUI.bench) executarBenchmark();
  }
}

document.querySelectorAll(".aba").forEach((b) => b.addEventListener("click", () => trocarView(b.dataset.view)));

// registrar (ENQUEUE)
const dlg = $("#dlg-registrar");
$("#btn-registrar").addEventListener("click", () => { $("#form-registrar").reset(); dlg.showModal(); });
dlg.querySelector("[data-fechar]").addEventListener("click", () => dlg.close());
$("#form-registrar").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const corpo = Object.fromEntries(new FormData(ev.target));
  const r = await operar(api("POST", "/api/ocorrencias", corpo).then((res) => {
    estadoUI.destacar = res.ocorrencia.id;
    return res;
  }), (res) => `#${res.ocorrencia.id} ${res.ocorrencia.nome} entrou no fim da fila ${NOME_RISCO[res.ocorrencia.classificacao]}`);
  if (r) dlg.close();
});

// chamar proximo (DEQUEUE + vetor)
$("#btn-chamar").addEventListener("click", () =>
  operar(api("POST", "/api/chamar").then((res) => {
    estadoUI.destacar = res.ocorrencia.id;
    estadoUI.ocorrenciaSelecionada = res.ocorrencia.id;
    return res;
  }), (res) => `#${res.ocorrencia.id} ${res.ocorrencia.nome} chamado para o leito ${res.ocorrencia.leito + 1}`));

// desfazer (POP)
$("#btn-desfazer").addEventListener("click", () =>
  operar(api("POST", "/api/desfazer"),
    (res) => `${NOME_ACAO[res.acao.tipo]} de #${res.acao.dados.ocorrencia_id} desfeita`));

// clique em qualquer no de fila, leito ou linha da tabela abre a linha do tempo
document.addEventListener("click", (ev) => {
  const alvo = ev.target.closest("[data-oc]");
  if (!alvo) return;
  if (alvo.closest("#view-relatorio")) trocarView("operacao");
  selecionarOcorrencia(alvo.dataset.oc);
});

$("#sel-ocorrencia").addEventListener("change", (ev) => {
  if (ev.target.value) selecionarOcorrencia(ev.target.value);
});

// navegacao da lista dupla, formularios de evolucao/finalizacao (delegacao)
$("#linha").addEventListener("click", (ev) => {
  const nav = ev.target.closest("[data-nav]");
  if (nav) carregarLinha(nav.dataset.nav, false);
  const no = ev.target.closest(".no-tempo");
  if (no) irParaIndice(Number(no.dataset.indice));
});

/** Move o cursor ate o indice clicado usando apenas anterior/proximo (O(1) por passo). */
async function irParaIndice(destino) {
  const id = estadoUI.ocorrenciaSelecionada;
  let info = await api("GET", `/api/ocorrencias/${id}/linha-do-tempo?direcao=atual`);
  while (info.cursor !== destino) {
    info = await api("GET", `/api/ocorrencias/${id}/linha-do-tempo?direcao=${info.cursor < destino ? "proximo" : "anterior"}`);
  }
  desenharLinha(info);
}

$("#linha").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const id = estadoUI.ocorrenciaSelecionada;
  const corpo = Object.fromEntries(new FormData(ev.target));
  if (ev.target.id === "form-evolucao") {
    operar(api("POST", `/api/ocorrencias/${id}/evolucao`, corpo),
      () => `Registro adicionado ao prontuário de #${id}`);
  } else if (ev.target.id === "form-finalizar") {
    operar(api("POST", `/api/ocorrencias/${id}/finalizar`, corpo),
      (res) => `#${id} finalizada (${res.ocorrencia.desfecho.toLowerCase()}), leito liberado`);
  }
});

$("#form-relatorio").addEventListener("submit", (ev) => { ev.preventDefault(); gerarRelatorio(); });
$("#form-relatorio").addEventListener("change", gerarRelatorio);
$("#form-bench").addEventListener("submit", (ev) => { ev.preventDefault(); executarBenchmark(); });
$("#form-bench").querySelectorAll("select").forEach((el) => el.addEventListener("change", desenharBenchmark));

// ------------------------------- inicio -------------------------------

atualizar();
// nao atualiza enquanto o usuario digita (evita apagar o formulario aberto)
setInterval(() => {
  const digitando = document.activeElement && document.activeElement.closest("form");
  if (!document.hidden && !dlg.open && !digitando) atualizar();
}, ATUALIZACAO_MS);
