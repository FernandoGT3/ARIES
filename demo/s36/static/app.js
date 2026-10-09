"use strict";

const $ = (id) => document.getElementById(id);
const state = { overview: null, view: "overview", selected: null, generation: 0, evidenceRequest: 0 };
const names = { overview: "Visão geral", documents: "Documentos", queue: "Fila experimental" };
const descriptions = { overview: "Explore as análises e os trechos que sustentam os resultados.", documents: "Filtre a amostra e abra os resultados de cada documento.", queue: "Consulte candidatos à revisão futura e suas justificativas." };
const states = { SUCCEEDED: "Concluída", FAILED: "Falha operacional", SKIPPED: "Não executada após falha", NO_SUPPORTED_EXTRACTION: "Sem extração suportada", SUPPORTED_EXTRACTION: "Extração suportada", SUMMARIZED: "Resumo disponível", NO_SUITABLE_SENTENCE: "Sem sentença adequada", UNSUPPORTED_LANGUAGE: "Idioma não suportado", TEXT_UNAVAILABLE: "Texto indisponível", TEXT_NOT_AUTHORIZED: "Texto não autorizado", classified: "Classificado", abstained: "Abstenção" };
const stageNames = { preparation: "Preparação", classification: "Classificação", extraction: "Menções e eventos candidatos", summarization: "Resumo extrativo", prioritization: "Priorização", mentions: "Menção lexical", events: "Evento candidato" };
const display = (value) => value === null || value === undefined ? "Não disponível" : String(value);
const statusText = (value) => states[value] || display(value);

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}
function fields(parent, values) {
  const list = el("dl");
  for (const [name, value] of Object.entries(values)) list.append(el("dt", name), el("dd", display(value)));
  parent.append(list);
}
function action(text, callback, className = "link-button") {
  const node = el("button", text, className);
  node.type = "button";
  node.addEventListener("click", callback);
  return node;
}
async function get(path, params = {}) {
  const query = new URLSearchParams(params).toString();
  const response = await fetch(path + (query ? "?" + query : ""), { cache: "no-store", credentials: "omit" });
  const data = await response.json();
  if (!response.ok) throw new Error(data.message || "Não foi possível validar a consulta.");
  return data;
}
function fail(error) {
  state.generation += 1;
  state.evidenceRequest += 1;
  state.overview = state.selected = null;
  for (const id of ["overview", "documents", "queue", "detail"]) $(id).hidden = true;
  for (const id of ["metrics", "distributions", "document-rows", "queue-items", "analysis", "evidence"]) $(id).replaceChildren();
  $("error").textContent = error.message || "Consulta indisponível. Verifique o ambiente local.";
  $("error").hidden = false;
  $("status").textContent = "Consulta bloqueada; nenhum resultado parcial é exibido.";
}
function setView(view) {
  state.view = view;
  $("page-title").textContent = names[view];
  $("page-description").textContent = descriptions[view];
  document.querySelectorAll("nav button").forEach((button) => {
    if (button.dataset.view === view) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  $("overview").hidden = !state.overview || view !== "overview";
  $("documents").hidden = !state.overview || view === "queue";
  $("queue").hidden = !state.overview || view !== "queue";
}
function distribution(title, values, prefix = "") {
  const box = el("div", null, "distribution");
  box.append(el("h3", title));
  for (const [key, value] of Object.entries(values)) {
    const row = el("p"); row.append(el("span", prefix + key), el("strong", value)); box.append(row);
  }
  return box;
}
function metrics(report) {
  $("metrics").replaceChildren();
  const items = [
    ["Documentos", report.documents, "Snapshots existentes"],
    ["Menções", report.mentions, `${report.extractions.SUPPORTED_EXTRACTION ?? 0} documentos com extração`],
    ["Resumos", report.summaries.SUMMARIZED ?? 0, `${report.evidence_spans} trechos de evidência`],
    ["Candidatos à revisão", report.review_candidates, "Revisão futura"],
    ["Alertas autorizados", report.alert_authorized === false ? 0 : "Estado inesperado", "Sem liberação operacional"],
  ];
  for (const [title, value, note] of items) {
    const card = el("div", null, "metric"); card.append(el("p", title), el("strong", value), el("span", note)); $("metrics").append(card);
  }
  $("distributions").replaceChildren(distribution("Fontes consultadas", report.sources), distribution("Classificação experimental", report.labels), distribution("Prioridade ordinal", report.scores, "Score "));
  $("status").textContent = `Consulta validada · ${report.documents} documentos · ${report.candidate_events} eventos candidatos · ${report.error_count} falhas de processamento`;
}
function filters() {
  for (const [id, key, fallback] of [["source-filter", "source", "Todas as fontes"], ["label-filter", "label", "Todas as classificações"]]) {
    const select = $(id); select.replaceChildren(new Option(fallback, ""));
    for (const value of new Set(state.overview.items.map((r) => r[key]))) select.add(new Option(value ?? "Sem label / abstenção / erro", value ?? "absent"));
  }
  $("priority-filter").value = "";
}
function renderDocuments() {
  if (!state.overview) return;
  const source = $("source-filter").value, label = $("label-filter").value, score = $("priority-filter").value;
  const rows = state.overview.items.filter((r) => (!source || source === r.source) && (!label || label === (r.label ?? "absent")) && (!score || score === String(r.score ?? "absent")));
  $("document-count").textContent = `${rows.length} / ${state.overview.items.length}`;
  $("document-rows").replaceChildren();
  for (const row of rows) {
    const tr = el("tr"), identity = el("td"), origin = el("td", row.source), classification = el("td"), phases = el("td"), priority = el("td"), open = el("td");
    identity.append(el("strong", row.presentation_id), el("p", row.description || "Sem descrição disponibilizada pelo resumo."));
    origin.append(el("small", row.published_at ? `Publicação: ${row.published_at}` : row.collected_at ? `Coleta: ${row.collected_at}` : "Data não disponível"));
    classification.append(el("span", row.label ?? (row.stages.classification === "SUCCEEDED" ? "Abstenção" : "Sem resultado"), "label"), el("small", statusText(row.stages.classification)));
    phases.append(el("span", row.extraction ? statusText(row.extraction) : statusText(row.stages.extraction)), el("small", row.summary ? statusText(row.summary) : statusText(row.stages.summarization)));
    priority.append(el("strong", row.score === null ? "Sem score" : `Score ${row.score}`), el("small", row.requires_human_review === true ? "Revisão futura" : row.requires_human_review === false ? "Fora da fila" : "Sem resultado"));
    open.append(action("Explorar →", () => openDocument(row.document_id)));
    tr.append(identity, origin, classification, phases, priority, open); $("document-rows").append(tr);
  }
  if (!rows.length) { const tr = el("tr"), cell = el("td", "Nenhum documento corresponde aos filtros.", "empty"); cell.colSpan = 6; tr.append(cell); $("document-rows").append(tr); }
}
function renderQueue() {
  $("queue-items").replaceChildren();
  for (const [index, item] of state.overview.queue.review_items.entries()) {
    const row = state.overview.items.find((r) => r.document_id === item.document_id);
    const box = el("div", null, "item");
    box.append(el("h3", `${index + 1}. ${row.presentation_id} · ${row.source} · Score ${item.review_priority}`));
    fields(box, { Motivo: item.reason, "Menções vinculadas": item.mention_ids.length, "Eventos vinculados": item.event_reviews.length, Revisão: "Futura; não realizada", "Alerta autorizado": item.alert_authorized === false ? "NÃO" : "Estado inesperado" });
    box.append(action("Explorar justificativa e evidências →", () => openDocument(item.document_id)));
    $("queue-items").append(box);
  }
  if (!state.overview.queue.review_items.length) $("queue-items").append(el("p", "Nenhum candidato na fila experimental.", "empty"));
  if (state.overview.queue.processing_errors.length) $("queue-items").append(el("p", `${state.overview.queue.processing_errors.length} documento(s) com falha; não receberam score zero. Consulte a listagem.`, "notice"));
}
function evidenceButton(stage, index, span) {
  const button = action(`Ver evidência ${index + 1} · ${span.field} [${span.start}, ${span.end})`, () => openEvidence(stage, index), "evidence-button");
  button.dataset.stage = stage; button.dataset.index = String(index);
  return button;
}
function reference(parent, values) {
  const disclosure = el("details"), body = el("div", null, "reference");
  disclosure.append(el("summary", "Referências verificáveis")); fields(body, values); disclosure.append(body); parent.append(disclosure);
}
function renderDetail(result) {
  $("analysis").replaceChildren();
  const origin = el("article", null, "panel"); origin.append(el("h3", "Identificação e proveniência"));
  fields(origin, { Fonte: result.source.source_name, "Identificador externo": result.source.external_id, Publicação: result.source.published_at_raw, Coleta: result.source.collected_at, "Escopo do conteúdo": result.source.content_scope });
  if (result.source.original_url) {
    const link = el("a", "Abrir referência na fonte original ↗"); link.href = result.source.original_url; link.target = "_blank"; link.rel = "noopener noreferrer";
    origin.append(link, el("p", "Abre a fonte externa somente ao clicar.", "footnote"));
  }
  reference(origin, { Documento: result.document_id, Versão: result.document_version, Preparado: result.prepared_id, "Referência de direitos": result.rights_reference, Execução: result.execution_id });
  $("analysis").append(origin);
  for (const [name, step] of Object.entries(result.stages)) {
    const box = el("article", null, "panel"); box.append(el("h3", stageNames[name]), el("span", statusText(step.status), "label"));
    const value = step.result;
    if (!value) { box.append(el("p", step.error_code || "Etapa sem resultado após falha anterior.", "empty")); $("analysis").append(box); continue; }
    if (name === "preparation") fields(box, { Transformação: value.transformation_version, Configuração: value.configuration_version });
    if (name === "classification") {
      fields(box, { "Label experimental": value.label, Estado: statusText(value.decision), Motivo: value.reason_code, Método: value.classifier_id, Versão: value.classifier_version, "Instante da classificação": value.created_at });
      if (!value.evidence.length) box.append(el("p", "Sem trecho de evidência neste resultado.", "empty"));
      value.evidence.forEach((span, i) => box.append(evidenceButton(name, i, span)));
    }
    if (name === "extraction") {
      fields(box, { Estado: statusText(value.state), Método: value.method, Versão: value.version });
      if (!value.mentions.length) box.append(el("p", "Nenhuma menção suportada por este extrator. Isso não é evidência de ausência científica de AMR.", "empty"));
      value.mentions.forEach((mention, i) => {
        const item = el("div", null, "item"); item.append(el("strong", mention.text));
        fields(item, { Categoria: mention.category, "Alias lexical": mention.normalized, Regra: mention.rule_id }); item.append(evidenceButton("mentions", i, mention.evidence)); box.append(item);
      });
      box.append(el("h3", "Eventos candidatos"));
      if (!value.events.length) box.append(el("p", "Nenhum evento candidato produzido pela gramática disponível.", "empty"));
      value.events.forEach((event, i) => {
        const item = el("div", null, "item"); item.append(el("blockquote", event.text));
        fields(item, { Tipo: event.event_type, Estado: event.state, Negação: event.negation, Incerteza: event.uncertainty, Regra: event.rule_id });
        item.append(el("p", "Qualificadores restritos à gramática; not_detected não significa confirmação.", "footnote"), evidenceButton("events", i, event.evidence)); box.append(item);
      });
    }
    if (name === "summarization") {
      fields(box, { Estado: statusText(value.status), Método: value.method, Versão: value.version });
      box.append(el("blockquote", value.summary || "Nenhum resumo textual disponível."));
      value.evidence.forEach((part, i) => box.append(evidenceButton(name, i, part.span)));
      box.append(el("p", "Trechos extrativos podem omitir contexto. Não constituem conclusão científica validada.", "footnote"));
      reference(box, { Limitações: value.limitations.join(" · "), "IDs de menções no resumo": value.lexical_mention_ids.join(" · ") || "Nenhum", "IDs de eventos no resumo": value.candidate_event_ids.join(" · ") || "Nenhum" });
    }
    if (name === "prioritization") {
      fields(box, { "Score ordinal": value.decision.review_priority, Estado: value.state, Motivo: value.decision.reason_code, Método: value.method, Versão: value.version, "Revisão futura": value.requires_human_review ? "Indicada; não realizada" : "Fora da fila", "Alerta autorizado": value.alert_authorized === false ? "NÃO" : "Estado inesperado" });
      const extraction = result.stages.extraction.result;
      extraction.mentions.forEach((m, i) => { if (value.decision.mention_ids.includes(m.mention_id)) box.append(evidenceButton("mentions", i, m.evidence)); });
      value.decision.event_reviews.forEach((review) => {
        const i = extraction.events.findIndex((e) => e.event_id === review.event_id);
        box.append(el("p", `${review.reason_code} · negação: ${review.negation} · incerteza: ${review.uncertainty}`, "footnote"));
        if (i >= 0) box.append(evidenceButton("events", i, extraction.events[i].evidence));
      });
      box.append(el("p", "Prioridade experimental não equivale a risco sanitário confirmado.", "footnote"));
    }
    if (value.result_id || value.result_sha256) reference(box, { "ID do resultado": value.result_id, "Hash do resultado": value.result_sha256 });
    $("analysis").append(box);
  }
}
async function openDocument(identity) {
  const generation = ++state.generation;
  state.evidenceRequest += 1;
  state.selected = null;
  $("detail").hidden = true;
  $("analysis").replaceChildren(); $("evidence").replaceChildren();
  $("status").textContent = "Revalidando documento, direitos e proveniência…";
  try {
    const result = await get("/api/document", { id: identity });
    if (generation !== state.generation) return;
    state.selected = result;
    const item = state.overview.items.find((r) => r.document_id === identity);
    $("detail-title").textContent = `${item.presentation_id} · ${result.source.source_name}`;
    renderDetail(result);
    $("evidence").append(el("p", "Selecione uma evidência para conferir o trecho literal e sua origem.", "empty"));
    $("detail").hidden = false;
    $("status").textContent = "Documento validado pelo S35-P. Consulta somente leitura.";
    $("detail-title").focus();
  } catch (error) { if (generation === state.generation) fail(error); }
}
async function openEvidence(stage, index) {
  if (!state.selected) return;
  const identity = state.selected.document_id, request = ++state.evidenceRequest;
  $("evidence").replaceChildren(el("p", "Revalidando evidência e direitos…"));
  try {
    const result = await get("/api/evidence", { id: identity, stage, index });
    if (request !== state.evidenceRequest || state.selected?.document_id !== identity) return;
    const target = $("evidence"); target.replaceChildren();
    fields(target, { Etapa: stageNames[stage], Campo: result.evidence.field, Intervalo: `[${result.evidence.start}, ${result.evidence.end})`, Categoria: result.category, Regra: result.rule });
    const quote = el("blockquote");
    if (result.context) quote.append(document.createTextNode(result.context.before), el("mark", result.context.selected), document.createTextNode(result.context.after));
    else quote.append(el("mark", result.text));
    target.append(quote, el("p", result.context ? "Destaque no contexto de uma sentença autorizada do resumo." : "Trecho literal disponível; contexto ampliado não fornecido nesta consulta.", "footnote"));
    fields(target, { "Vínculo à etapa": stageNames[stage], "Referenciado pela prioridade": result.used_by_priority ? "Sim" : "Não diretamente", "Motivo de prioridade": result.priority_reason });
    reference(target, { Preparado: result.prepared_id, "Versão de origem": result.source_document_version, Coordenadas: result.coordinate_system });
    target.append(el("p", "Offsets canônicos em pontos de código Unicode no preparado; não são coordenadas do HTML bruto.", "footnote"));
    target.scrollIntoView({ block: "nearest" });
  } catch (error) { if (request === state.evidenceRequest) fail(error); }
}
async function load() {
  const generation = ++state.generation;
  state.evidenceRequest += 1;
  state.selected = state.overview = null;
  $("error").hidden = true; $("detail").hidden = true;
  $("analysis").replaceChildren(); $("evidence").replaceChildren();
  setView(state.view);
  $("reload").disabled = true;
  $("status").textContent = "Carregando e validando resultados…";
  try {
    const result = await get("/api/overview");
    if (generation !== state.generation) return;
    state.overview = result;
    metrics(result.summary); filters(); renderDocuments(); renderQueue(); setView(state.view);
  } catch (error) { if (generation === state.generation) fail(error); }
  finally { $("reload").disabled = false; }
}
document.querySelectorAll("nav button").forEach((button) => button.addEventListener("click", () => setView(button.dataset.view)));
for (const id of ["source-filter", "label-filter", "priority-filter"]) $(id).addEventListener("change", renderDocuments);
$("reload").addEventListener("click", load);
$("close-detail").addEventListener("click", () => { state.generation += 1; state.evidenceRequest += 1; state.selected = null; $("detail").hidden = true; $("analysis").replaceChildren(); $("evidence").replaceChildren(); });
load();
