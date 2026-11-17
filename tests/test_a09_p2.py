"""A09-P2: avaliações consultivas derivadas de C0/C1-v2, somente fixtures autorais.

Linhas sintéticas exercitam cada regra em ``build_entry``. Os pacotes C0/C1-v2 vêm dos
produtores canônicos com executor autoral (fixture S51 ``packages``): sem modelo, rede,
porta fixa ou GCP. Nenhum artefato real do E23 é lido por esta suíte.
"""

import json
import sys
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import pytest

# Raiz do repositório: `demo.*` também sob `pytest` direto (CI), não só `python -m`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from a09_consultative.__main__ import main
from a09_consultative.contracts import OriginRef
from a09_consultative.derived import (
    FILES,
    RECEIPT_SCHEMA,
    RECORD_FILES,
    availability,
    derive,
    persist,
    reopen_derived,
    verify,
)
from a09_consultative.policy import evaluate
from a09_consultative.sources import C0, C1V2, Sources, build_entry, entries, pair, reopen_sources
from demo.s51.c1v2 import outcome
from demo.s51.presentation import C0Presentation
from s39_p.storage import hashes, save, unseal
from test_a09_consultative import generative
from test_a09_consultative import s34 as s34_inputs
from test_extraction import extract
from test_s51_portal import forbid_processing
from test_s51_portal_c1v2 import authored_corpus as authored_corpus
from test_s51_portal_c1v2 import packages as packages
from test_s51_portal_c1v2 import request_data as request_data
from test_s51_portal_c1v2 import v2 as v2

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.baseline import ConservativePrioritizer

ORIGIN = {
    C0: OriginRef("RULE_BASELINE", C0, "a" * 64),
    C1V2: OriginRef("GENERATIVE", C1V2, "b" * 64),
}


# -- linhas sintéticas no formato S51 -----------------------------------------


def stage(status, result=None, reason=None):
    return {
        "status": status,
        "reason": reason,
        "result": None if result is None else result.to_mapping(),
    }


def entry(condition, p, a05, a06, a08, *, state="DISPLAYABLE", authorized=True, version=None):
    row = {
        "rank": 1,
        "candidate_id": "authored-1",
        "document_id": p.source_document_id,
        "document_version": version or p.source_document_version,
        "prepared_id": p.prepared_id,
        "prepared_sha256": p.output_sha256,
        "content_sha256": p.content_sha256,
        "stages": {"A05": a05, "A06": a06, "A08": a08},
    }
    source = {
        "prepared": p.to_mapping(),
        "candidate": {"example_id": "authored-1"},
        "fields": ["normalized_title", "prepared_text"],
    }
    reason = None if state == "DISPLAYABLE" else "RIGHTS_REVOKED"
    return build_entry(
        condition,
        ORIGIN[condition],
        "c" * 64,
        row,
        source,
        state,
        reason,
        s34_authorized=authorized,
    )


def no_s34(monkeypatch):
    monkeypatch.setattr(
        ConservativePrioritizer, "assess", lambda *a, **k: pytest.fail("S34 indevida")
    )


SKIP = stage("SKIPPED", reason="A05_DID_NOT_FORWARD_RELEVANT")
UPSTREAM = stage("SKIPPED", reason="UPSTREAM_OPERATIONAL_ERROR")


# -- C0 ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,relevant_fixture,score",
    [
        ("Humans, animals and wastewater were studied.", True, 0),
        ("Antimicrobial resistance is a concern.", False, 1),
        ("Antibiotic resistance was detected.", False, 2),
    ],
)
def test_c0_eligible_receives_independent_s34(text, relevant_fixture, score):
    p, c, e, s, _ = s34_inputs(text, relevant_fixture=relevant_fixture)
    item = entry(C0, p, stage("SUCCEEDED", c), stage("SUCCEEDED", e), stage("SUCCEEDED", s))
    assert item.s34_status == "DERIVED"
    derived = item.item.s34_assessment
    assert derived.decision.review_priority == score
    # Mesmo priorizador e versão: idêntico ao S34 calculado diretamente.
    direct = ConservativePrioritizer().assess(p, c, e, s, authorized=True)
    assert derived.to_mapping() == direct.to_mapping()
    result = evaluate(item.item)
    assert (result.routing, result.score) == ("S34_COMPATIBLE", score)
    assert result.alert_authorized is False


def test_c0_ineligible_documents_never_receive_s34(monkeypatch):
    pi, ci, _ = extract("No recognized words.")
    pa, ca, _ = extract("Antimicrobial resistance", language=None)
    p, c, e, s, _ = s34_inputs("Antibiotic resistance was detected.")
    no_s34(monkeypatch)
    failure = stage("OPERATIONAL_ERROR", reason="ContractError")
    cases = [
        (pi, stage("SUCCEEDED", ci), SKIP, SKIP, "NOT_RELEVANT", "NOT_FORWARDED", "A05"),
        (pa, stage("ABSTAINED", ca), SKIP, SKIP, "ABSTAINED", "NOT_FORWARDED", "A05"),
        (p, failure, UPSTREAM, UPSTREAM, "PROCESSING_ERROR", "UPSTREAM_INCOMPLETE", "A05"),
        (
            p,
            stage("SUCCEEDED", c),
            failure,
            UPSTREAM,
            "PROCESSING_ERROR",
            "UPSTREAM_INCOMPLETE",
            "A06",
        ),
        (
            p,
            stage("SUCCEEDED", c),
            stage("SUCCEEDED", e),
            failure,
            "PROCESSING_ERROR",
            "UPSTREAM_INCOMPLETE",
            "A08",
        ),
    ]
    for document, a05, a06, a08, routing, status, reason_stage in cases:
        item = entry(C0, document, a05, a06, a08)
        assert item.s34_status == status
        assert item.item.s34_assessment is None
        result = evaluate(item.item)
        assert (result.routing, result.reason.stage, result.score) == (
            routing,
            reason_stage,
            None,
        )


def test_c0_method_identity_and_authorization_rejected():
    p, c, e, s, _ = s34_inputs("Antibiotic resistance was detected.")
    g = generative(p, c, e)
    with pytest.raises(ContractError, match="A09P2_C0_METHOD_INCOMPATIBLE"):
        entry(C0, p, stage("SUCCEEDED", c), stage("SUCCEEDED", g), SKIP)
    with pytest.raises(ContractError, match="A09P2_IDENTITY_MISMATCH"):
        entry(
            C0,
            p,
            stage("SUCCEEDED", c),
            stage("SUCCEEDED", e),
            stage("SUCCEEDED", s),
            version="other",
        )
    # Sem a verificação de direitos concluída, o priorizador não é chamado.
    with pytest.raises(ContractError, match="A09P2_DERIVATION_NOT_AUTHORIZED"):
        entry(
            C0,
            p,
            stage("SUCCEEDED", c),
            stage("SUCCEEDED", e),
            stage("SUCCEEDED", s),
            authorized=False,
        )


# -- C1-v2 -------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,attribute",
    [
        ("Antibiotic resistance was not detected.", "negation"),
        ("Antibiotic resistance was possibly detected.", "uncertainty"),
    ],
)
def test_c1v2_valid_generative_extraction_needs_review_without_score(monkeypatch, text, attribute):
    p, c, e = extract(text)
    g = generative(p, c, e)
    no_s34(monkeypatch)
    item = entry(C1V2, p, stage("SUCCEEDED", c), stage("SUCCEEDED", g), stage("INVALID_RESPONSE"))
    assert item.s34_status == "NOT_APPLICABLE_GENERATIVE"
    result = evaluate(item.item)
    assert (result.routing, result.score, result.review.indication) == (
        "NEEDS_HUMAN_REVIEW",
        None,
        "REQUIRED",
    )
    (event,) = result.support.events
    assert getattr(event, attribute) == "explicit"
    assert event.candidate_state == "TEXTUAL_CANDIDATE_NOT_CONFIRMED"
    assert "SUMMARY_NOT_AVAILABLE" in [x.code for x in result.limitations]


def test_c1v2_outcomes_keep_s51_semantics(monkeypatch):
    no_s34(monkeypatch)
    p, c, e = extract("Antibiotic resistance was detected.")
    empty = generative(p, c, e, keep_mentions=False, keep_events=False)
    up = stage("SKIPPED", reason="UPSTREAM_INVALID_RESPONSE")
    cases = [
        (
            stage("SUCCEEDED", c),
            stage("SUCCEEDED", empty),
            up,
            "VALID_EMPTY",
            ("INCOMPLETE", "GENERATIVE_EXTRACTION_EMPTY"),
        ),
        (
            stage("SUCCEEDED", c),
            stage("INVALID_RESPONSE"),
            up,
            "REJECTED",
            ("PROCESSING_ERROR", "CONTRACT_REJECTED"),
        ),
        (
            stage("SUCCEEDED", c),
            stage("PREFLIGHT_FAILED"),
            up,
            "BLOCKED_BEFORE_SEND",
            ("PROCESSING_ERROR", "BLOCKED_BEFORE_SEND"),
        ),
        (
            stage("SUCCEEDED", c),
            stage("SKIPPED"),
            stage("SKIPPED"),
            "SKIPPED",
            ("INCOMPLETE", "STAGE_NOT_EXECUTED"),
        ),
        (
            stage("OPERATIONAL_ERROR", reason="ContractError"),
            up,
            up,
            "SKIPPED_UPSTREAM_FAILURE",
            ("PROCESSING_ERROR", "OPERATIONAL_ERROR"),
        ),
    ]
    for a05, a06, a08, a06_outcome, expected in cases:
        item = entry(C1V2, p, a05, a06, a08)
        assert item.item.a06.outcome == a06_outcome == outcome("A06", a06, True)
        result = evaluate(item.item)
        assert (result.routing, result.reason.code) == expected
        assert result.score is None and result.s34_assessment_sha256 is None


# -- evidências e redação -----------------------------------------------------


def test_evidence_by_identity_redaction_and_no_text():
    p, c, e, s, _ = s34_inputs("Antibiotic resistance was detected.")
    stages = (stage("SUCCEEDED", c), stage("SUCCEEDED", e), stage("SUCCEEDED", s))
    shown = evaluate(entry(C0, p, *stages).item)
    assert shown.support.status == "AVAILABLE"
    assert all(r.evidence_id for r in shown.support.references)
    hidden = evaluate(entry(C0, p, *stages, state="REDACTED").item)
    assert hidden.support.status == "REDACTED"
    assert all(r.evidence_id is None for r in hidden.support.references)
    assert hidden.score == shown.score  # redação muda a exibição, não a avaliação
    for result in (shown, hidden):
        dumped = json.dumps(result.to_mapping())
        assert "Antibiotic resistance was detected" not in dumped
        assert "Antibiotic resistance" not in dumped


def test_pairing_rejects_missing_swapped_divergent_and_duplicate():
    def row(n, digest="d"):
        value = {
            "candidate_id": f"c{n}",
            "prepared_id": f"p{n}",
            "prepared_sha256": digest * 64,
            "content_sha256": "e" * 64,
            "rank": n,
            "document_id": f"doc{n}",
            "document_version": "1",
        }
        return value, {"candidate": {"example_id": f"c{n}"}}

    def origin(rows, *, attempts=False, corpus="f"):
        built = [("id", r, s, "DISPLAYABLE", None, *([{}] if attempts else [])) for r, s in rows]
        return {"corpus_sha256": corpus * 64, "rows": built}

    rows = [row(1), row(2)]
    pair(origin(rows), origin(rows, attempts=True))
    for right, code in (
        (origin(rows[::-1], attempts=True), "A09P2_PAIRING_MISMATCH"),
        (origin(rows[:1], attempts=True), "A09P2_PAIRING_MISMATCH"),
        (origin([rows[0], row(2, "0")], attempts=True), "A09P2_PAIRING_MISMATCH"),
        (origin(rows, attempts=True, corpus="0"), "A09P2_PAIRING_MISMATCH"),
    ):
        with pytest.raises(ContractError, match=code):
            pair(origin(rows), right)
    duplicated = [rows[0], rows[0]]
    with pytest.raises(ContractError, match="A09P2_DUPLICATE_CANDIDATE"):
        pair(origin(duplicated), origin(duplicated, attempts=True))


# -- pacotes autorais C0/C1-v2 ------------------------------------------------


def sources_for(p):
    return Sources(p.corpus, p.sha, p.c0, p.batch, p.ledger, p.manifest)


def snapshot(*roots):
    files = {}
    for root in roots:
        paths = [root] if root.is_file() else sorted(x for x in root.rglob("*") if x.is_file())
        files.update({str(x): sha256(x.read_bytes()).hexdigest() for x in paths})
    return files


def test_full_cycle_read_only_reopen_verify_and_cli(packages, monkeypatch, capsys):
    p = packages
    forbid_processing(monkeypatch)
    for target in (
        "s51_b_c1.gcp_resumability.run_gcp_live_increment",
        "s51_b_c1.runner._run_document",
    ):
        monkeypatch.setattr(target, lambda *a, **k: pytest.fail("C1 reexecutado"))
    before = snapshot(p.corpus, p.c0, p.batch, p.ledger)
    sources, out = sources_for(p), p.root / "a09-p2"
    package = persist(derive(sources, lambda: p.now), out, sources)
    assert snapshot(p.corpus, p.c0, p.batch, p.ledger) == before
    counts = package["manifest.json"]["counts"]
    assert counts["assessments"] == 46
    assert {c: counts["conditions"][c]["documents"] for c in (C0, C1V2)} == {C0: 23, C1V2: 23}
    c0_rows = unseal(p.c0 / "results.json")["rows"]
    eligible = [
        r
        for r in c0_rows
        if r["stages"]["A05"]["status"] == "SUCCEEDED"
        and r["stages"]["A05"]["result"]["label"] == "relevant"
        and r["stages"]["A06"]["status"] == r["stages"]["A08"]["status"] == "SUCCEEDED"
    ]
    assert (
        counts["s34_assessments"]
        == len(package["s34-assessments.json"]["records"])
        == len(eligible)
    )
    c1 = package[RECORD_FILES[C1V2]]["records"]
    assert all(r["assessment"]["score"] is None and r["s34_record_id"] is None for r in c1)
    reasons = {(r["assessment"]["reason"]["code"], r["assessment"]["reason"]["stage"]) for r in c1}
    assert {("OPERATIONAL_ERROR", "A05"), ("CONTRACT_REJECTED", "A06")} <= reasons
    # Desfechos A09 iguais ao desfecho S51 de cada etapa selada.
    origins = reopen_sources(sources, lambda: p.now)
    for record, (_, row, *_rest) in zip(c1, origins[C1V2]["rows"], strict=True):
        upstream = {u["stage"]: u["outcome"] for u in record["assessment"]["upstream"]}
        assert upstream == {n: outcome(n, row["stages"][n], True) for n in ("A05", "A06", "A08")}
    # Evidências ligadas aos mesmos evidence_id de apresentação do detalhe do portal.
    view = C0Presentation(p.c0, p.corpus, p.sha, clock=lambda: p.now)
    for record in package[RECORD_FILES[C0]]["records"][:3]:
        detail = view.document(record["query_identity"])["document"]["stages"]["A06"]["result"]
        portal = {m["mention_id"]: m["evidence_id"] for m in detail["mentions"]}
        portal.update({x["event_id"]: x["evidence_id"] for x in detail["events"]})
        for ref in record["assessment"]["support"]["references"]:
            assert ref["status"] == "AVAILABLE" and ref["evidence_id"] == portal[ref["target_id"]]
    # Nenhum texto documental nos artefatos derivados.
    texts = [
        row["prepared"]["prepared_text"]
        for row in unseal(p.corpus / "corpus.json")["request"]["candidates"]
        if row["prepared"].get("prepared_text")
    ]
    written = "".join((out / name).read_text() for name in (*FILES, "receipt.json"))
    assert all(text[:60] not in written for text in texts)
    assert reopen_derived(out)["manifest.json"] == package["manifest.json"]
    assert verify(out, sources, lambda: p.now)["verified"] is True
    args = [
        "--corpus",
        str(p.corpus),
        "--corpus-sha256",
        p.sha,
        "--c0",
        str(p.c0),
        "--c1v2-batch",
        str(p.batch),
        "--c1v2-ledger",
        str(p.ledger),
        "--c1v2-manifest-sha256",
        p.manifest,
    ]
    capsys.readouterr()
    assert main(["reopen", "--output", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["counts"] == counts
    assert main(["derive", *args, "--output", str(p.root / "a09-cli")]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["manifest_sha256"] == package["receipt"]["manifest_sha256"]
    assert main(["derive", *args, "--output", str(out)]) == 2  # nunca sobrescreve
    assert snapshot(p.corpus, p.c0, p.batch, p.ledger) == before


def test_determinism_order_independence_and_paths(packages, tmp_path):
    p = packages
    sources = sources_for(p)
    first, second = derive(sources, lambda: p.now), derive(sources, lambda: p.now)
    assert first.artifacts() == second.artifacts()
    # Ordem de processamento não altera a avaliação de nenhum candidato.
    items = entries(reopen_sources(sources, lambda: p.now))
    reversed_results = {
        (x.condition, x.candidate_id): evaluate(x.item).to_mapping() for x in reversed(items)
    }
    for condition in (C0, C1V2):
        for record in first.records[condition]["records"]:
            assert record["assessment"] == reversed_results[(condition, record["candidate_id"])]
    a = persist(first, p.root / "a09-a", sources)
    b = persist(second, p.root / "a09-b", sources)
    assert a["receipt"]["manifest_sha256"] == b["receipt"]["manifest_sha256"]
    for target, code in (
        (p.root / "a09-a", "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"),
        (p.c0 / "a09", "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"),
        (tmp_path / "outside-data", "PRIVATE_DATA_PATH_REQUIRED"),
    ):
        with pytest.raises(ContractError, match=code):
            persist(first, target, sources)
    (p.root / "link").symlink_to(p.root / "a09-a")
    with pytest.raises(ContractError, match="UNSAFE_PATH"):
        persist(first, p.root / "link", sources)


def reseal(out, name, mutate):
    """Adultera um artefato e reconstrói selo, manifesto e recibo de forma consistente."""
    value = unseal(out / name)
    mutate(value)
    (out / name).unlink()
    save(out / name, value)
    if name != "manifest.json":
        manifest = unseal(out / "manifest.json")
        manifest["files"][name] = fingerprint(value)
        (out / "manifest.json").unlink()
        save(out / "manifest.json", manifest)
    receipt = unseal(out / "receipt.json")
    receipt.update(
        manifest_sha256=fingerprint(unseal(out / "manifest.json")), files=hashes(out, FILES)
    )
    assert receipt["schema"] == RECEIPT_SCHEMA
    (out / "receipt.json").unlink()
    save(out / "receipt.json", receipt)


def test_tampering_duplication_and_forgery_rejected(packages):
    p = packages
    sources = sources_for(p)
    derivation = derive(sources, lambda: p.now)

    def first_c1(field, value):
        def mutate(bundle):
            bundle["records"][0]["assessment"][field] = value

        return mutate

    def duplicate(bundle):
        bundle["records"][1] = bundle["records"][0]

    def s34_upstream(bundle):
        record = bundle["records"][0]
        record["upstream"]["summary_sha256"] = "0" * 64
        record["record_id"] = fingerprint({k: v for k, v in record.items() if k != "record_id"})

    def swap_document(bundle):
        a, b = bundle["records"][0], bundle["records"][1]
        a["document_id"], b["document_id"] = b["document_id"], a["document_id"]
        for record in (a, b):
            record["record_id"] = fingerprint({k: v for k, v in record.items() if k != "record_id"})

    def index_routing(index):
        index["entries"][0]["routing"] = "NOT_RELEVANT"

    def alert_manifest(manifest):
        manifest["alert_authorized"] = True

    cases = [
        (RECORD_FILES[C1V2], first_c1("alert_authorized", True), "A09_ALERT_FORBIDDEN"),
        (RECORD_FILES[C1V2], first_c1("score", 0), "A09_SCORE_NOT_ELIGIBLE"),
        (RECORD_FILES[C1V2], duplicate, "A09P2_CARDINALITY_INVALID"),
        (RECORD_FILES[C1V2], swap_document, "A09P2_RECORD_INVALID"),
        ("s34-assessments.json", s34_upstream, "A09P2_S34_INVALID"),
        ("index.json", index_routing, "A09P2_INDEX_MISMATCH"),
        ("manifest.json", alert_manifest, "A09P2_MANIFEST_INVALID"),
    ]
    for n, (name, mutate, code) in enumerate(cases):
        out = p.root / f"a09-tamper-{n}"
        persist(derivation, out, sources)
        reseal(out, name, mutate)
        with pytest.raises(ContractError, match=code):
            reopen_derived(out)
    raw = p.root / "a09-raw"
    persist(derivation, raw, sources)
    path = raw / RECORD_FILES[C0]
    data = path.read_bytes()
    path.write_bytes(data.replace(b'"S34_COMPATIBLE"', b'"NOT_RELEVANT"', 1))
    with pytest.raises(ContractError):
        reopen_derived(raw)
    extra = p.root / "a09-extra"
    persist(derivation, extra, sources)
    save(extra / "notes.json", {"x": 1})
    with pytest.raises(ContractError, match="A09P2_PACKAGE_INTEGRITY"):
        reopen_derived(extra)


def test_rights_gate_redaction_and_current_availability(packages, monkeypatch):
    p = packages
    sources = sources_for(p)
    late = p.now + timedelta(hours=2)  # autorizações autorais expiram em 1 h
    with pytest.raises(ContractError):
        derive(sources, lambda: late)
    with monkeypatch.context() as patched:
        patched.setattr(
            "a09_consultative.sources.validate_processing_authorization",
            lambda *a: (_ for _ in ()).throw(
                ContractError("S51_DOCUMENT_PROCESSING_RIGHTS_INVALID")
            ),
        )
        with pytest.raises(ContractError, match="A09P2_DERIVATION_NOT_AUTHORIZED"):
            derive(sources, lambda: p.now)
    # Redação de um documento: avaliação preservada, nenhum vínculo literal.
    import demo.s51.c1v2 as c1v2_module
    import demo.s51.presentation as presentation_module

    original = presentation_module.display_state
    first = unseal(p.c0 / "results.json")["rows"][0]["candidate_id"]

    def revoked(row, now):
        if row["candidate"]["example_id"] == first:
            return "REDACTED", "RIGHTS_REVOKED"
        return original(row, now)

    out = p.root / "a09-redacted"
    with monkeypatch.context() as patched:
        patched.setattr(presentation_module, "display_state", revoked)
        patched.setattr(c1v2_module, "display_state", revoked)
        package = persist(derive(sources, lambda: p.now), out, sources)
    record = package[RECORD_FILES[C0]]["records"][0]
    assert (record["candidate_id"], record["display_state"]) == (first, "REDACTED")
    assert record["assessment"]["support"]["status"] == "REDACTED"
    assert all(r["evidence_id"] is None for r in record["assessment"]["support"]["references"])
    assert package["index.json"]["entries"][0]["display_state"] == "REDACTED"
    # A apresentação usa o direito corrente, nunca o persistido.
    current = availability(out, sources, lambda: p.now)
    assert current[record["record_id"]]["display_state"] == "DISPLAYABLE"
    with pytest.raises(ContractError, match="A09P2_DERIVATION_MISMATCH"):
        verify(out, sources, lambda: p.now)
    with pytest.raises(ContractError):
        availability(out, sources, lambda: late)
    assert not (p.root / "a09-late").exists()
    # Fonte com identidade diferente não é aceita.
    with pytest.raises(ContractError):
        derive(replace(sources, c1v2_manifest_sha256="0" * 64), lambda: p.now)


def test_p2_reads_sources_only_through_read_only_interfaces():
    package = Path(__file__).resolve().parents[1] / "extensions" / "a09_consultative"
    for name in ("sources.py", "derived.py", "__main__.py"):
        source = (package / name).read_text(encoding="utf-8")
        for forbidden in (
            "execute_deterministic",
            "run_gcp_live_increment",
            "finalize_gcp_live_session",
            "operational_driver",
            "s51_b_c1v3",
            "LiveExecutor",
            "subprocess",
            "socket",
            "urllib",
            "gcloud",
        ):
            assert forbidden not in source, (name, forbidden)
