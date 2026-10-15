"use strict";
// S36 fornece componentes textuais, detalhes das cinco etapas e estilos.
// Aqui somente seleção, identidade e projeção consultiva S38 são substituídas.
const originName = () => $("kind").selectedOptions[0].textContent;
const classification = (r) => r.classification_decision === "abstained" ? "abstained" : (r.label ?? "Sem resultado");
function extraFilter(id, title, choices) {
  const label = el("label", title), select = el("select"); select.id = id;
  select.add(new Option("Todos", ""));
  choices.forEach((s) => select.add(new Option(s, s)));
  label.append(select); $("source-filter").parentElement.parentElement.append(label);
  select.addEventListener("change", renderDocuments);
}
extraFilter("stage-filter", "Estado de etapa", ["SUCCEEDED", "FAILED", "SKIPPED"]);
extraFilter("review-filter", "Revisão futura", ["true", "false", "indisponível"]);
const searchLabel = el("label", "Identidade / versão"), search = el("input");
search.id = "identity-filter"; search.type = "search"; searchLabel.append(search);
$("source-filter").parentElement.parentElement.append(searchLabel);
search.addEventListener("input", renderDocuments);

metrics = function(report) {
  $("metrics").replaceChildren(); $("distributions").replaceChildren();
  for (const [title, key] of [["Documentos", "documents"], ["Menções", "mentions"], ["Eventos candidatos", "candidate_events"], ["Evidências de resumo", "evidence_spans"], ["Revisão futura", "review_candidates"], ["Falhas operacionais", "error_count"], ["Alerta autorizado", "alert_authorized"]]) {
    const card = el("div", null, "metric"); card.append(el("p", title), el("strong", display(report[key]))); $("metrics").append(card);
  }
  for (const key of ["sources", "labels", "extractions", "summaries", "scores"]) {
    $("distributions").append(distribution(key, report[key] ?? { "Não disponível": "—" }));
  }
  $("status").textContent = `${originName()} · ${display(report.documents)} documentos · consulta validada`;
};
filters = function() {
  for (const [id, values] of [["source-filter", state.overview.items.map(r => r.source.source_name)], ["label-filter", state.overview.items.map(classification)]]) {
    $(id).replaceChildren(new Option("Todos", ""));
    for (const v of new Set(values)) $(id).add(new Option(display(v), display(v)));
  }
  for (const id of ["priority-filter", "stage-filter", "review-filter", "identity-filter"]) $(id).value = "";
};
renderDocuments = function() {
  if (!state.overview) return;
  const rows = state.overview.items.filter(r =>
    (!$("source-filter").value || $("source-filter").value === r.source.source_name) &&
    (!$("label-filter").value || $("label-filter").value === classification(r)) &&
    (!$("priority-filter").value || $("priority-filter").value === String(r.score ?? "absent")) &&
    (!$("stage-filter").value || Object.values(r.stages).includes($("stage-filter").value)) &&
    (!$("review-filter").value || $("review-filter").value === String(r.needs_review ?? "indisponível")) &&
    `${r.document_id} ${r.document_version} ${r.query_identity}`.includes($("identity-filter").value));
  $("document-count").textContent = `${rows.length} / ${state.overview.items.length}`;
  $("document-rows").replaceChildren();
  for (const r of rows) {
    const row = el("tr"), identity = el("td");
    identity.append(el("strong", r.document_id), el("small", `Versão: ${r.document_version}`), el("p", r.description ?? "Resumo não disponível"));
    const open = el("td"), origin = el("td", r.source.source_name); open.append(action("Explorar →", () => openDocument(r.query_identity)));
    origin.append(el("small", r.source.published_at_raw ? `Publicação: ${r.source.published_at_raw}` : r.source.collected_at ? `Coleta: ${r.source.collected_at}` : "Data não disponível"));
    row.append(identity, origin, el("td", `${classification(r)} · ${r.stages.classification}`), el("td", `${r.extraction ?? r.stages.extraction} / ${r.summary ?? r.stages.summarization}`), el("td", `Score ${r.score ?? "indisponível"} · revisão ${r.needs_review ?? "indisponível"}`), open);
    $("document-rows").append(row);
  }
};
renderQueue = function() {
  $("queue-items").replaceChildren(el("p", `${originName()} · alert_authorized=${display(state.overview.queue.alert_authorized)}`));
  for (const item of state.overview.queue.review_items) {
    const box = el("article", null, "item");
    fields(box, { Documento: item.document_id, Versão: item.document_version, Score: item.review_priority, Motivo: item.decision.reason_code, Alerta: item.alert_authorized });
    box.append(action("Explorar justificativa →", () => openDocument(item.query_identity))); $("queue-items").append(box);
  }
  $("queue-items").append(el("p", `${state.overview.queue.processing_errors.length} falhas operacionais; sem atribuição artificial de score zero.`));
};
const fetchProjection = (path, params = {}) => get(path, {kind: $("kind").value, ...params});
openDocument = async function(identity) {
  const generation = ++state.generation;
  state.evidenceRequest++; state.selected = null;
  $("detail").hidden = true; $("analysis").replaceChildren(); $("evidence").replaceChildren();
  try {
    const result = await fetchProjection("/api/document", {id: identity});
    if (generation !== state.generation) return;
    state.selected = result;
    renderDetail(result.analysis);
    $("detail-title").textContent = `${originName()} · ${result.analysis.document_id} · versão ${result.analysis.document_version}`;
    reference($("analysis"), {"Tipo de bundle": result.bundle_kind, "Identidade de consulta": result.query_identity, "Contrato de apresentação": result.presentation_version});
    $("evidence").append(el("p", "Selecione uma evidência existente. Ausência de trecho não é resultado científico negativo."));
    $("detail").hidden = false; $("detail-title").focus();
    $("status").textContent = `${originName()} · direitos e documento revalidados`;
  } catch (error) { if (generation === state.generation) fail(error); }
};
openEvidence = async function(stage, index) {
  if (!state.selected) return;
  const request = ++state.evidenceRequest, identity = state.selected.query_identity;
  $("evidence").replaceChildren();
  try {
    const result = await fetchProjection("/api/evidence", {id: identity, stage, index});
    if (request !== state.evidenceRequest) return;
    const target = $("evidence");
    fields(target, { Origem: result.bundle_kind, Documento: result.document_id, Versão: result.document_version, Etapa: stage, Campo: result.evidence.field, Intervalo: `[${result.evidence.start}, ${result.evidence.end})`, Preparado: result.prepared_id, Coordenadas: result.coordinate_system });
    const quote = el("blockquote");
    if (result.context) quote.append(document.createTextNode(result.context.before), el("mark", result.context.selected), document.createTextNode(result.context.after));
    else quote.append(el("mark", result.text));
    target.append(quote);
    // Qualificadores completos são dados textuais, nunca HTML nem offsets recalculados.
    fields(target, { Qualificadores: JSON.stringify(result.qualifiers), "Motivo de prioridade": result.priority?.decision?.reason_code });
    reference(target, { Direitos: result.rights_reference, Consulta: result.query_identity });
  } catch (error) { if (request === state.evidenceRequest) fail(error); }
};
load = async function() {
  const generation = ++state.generation;
  state.evidenceRequest++; state.selected = state.overview = null;
  $("error").hidden = true; $("detail").hidden = true;
  for (const id of ["analysis", "evidence", "metrics", "distributions", "document-rows", "queue-items"]) $(id).replaceChildren();
  setView(state.view); $("status").textContent = `${originName()} · revalidando consulta…`;
  try {
    const result = await fetchProjection("/api/overview");
    if (generation !== state.generation) return;
    state.overview = result; metrics(result.summary); filters(); renderDocuments(); renderQueue(); setView(state.view);
  } catch (error) { if (generation === state.generation) fail(error); }
};
document.querySelectorAll("nav button").forEach(button => button.addEventListener("click", () => setView(button.dataset.view)));
for (const id of ["source-filter", "label-filter", "priority-filter"]) $(id).addEventListener("change", renderDocuments);
$("reload").addEventListener("click", load); $("kind").addEventListener("change", load);
$("close-detail").addEventListener("click", () => { state.generation++; state.evidenceRequest++; state.selected = null; $("detail").hidden = true; $("analysis").replaceChildren(); $("evidence").replaceChildren(); });
load();
