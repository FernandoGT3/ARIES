"""A09-P2: compatibilidade histórica estrita de leitura (regressão do PR #12).

Os registros sintéticos vêm dos produtores canônicos com executor autoral (fixture S51
``packages``); a deriva de software é simulada substituindo ``implementation`` por um
dicionário com um hash diferente. O registro real do E23 só é reaberto, em modo
somente leitura, quando ``data/`` local o contém (nunca no CI).
"""

import ast
import sys
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import a09_consultative.derived as derived
import a09_consultative_compat as compat
from a09_consultative.derived import RECORD_FILES, availability, derive, persist, reopen_derived
from a09_consultative.sources import C0, C1V2
from demo.a09.presentation import A09Presentation
from s39_p.storage import save, unseal
from test_a09_p2 import reseal, snapshot, sources_for
from test_s51_portal_c1v2 import authored_corpus as authored_corpus
from test_s51_portal_c1v2 import packages as packages
from test_s51_portal_c1v2 import request_data as request_data
from test_s51_portal_c1v2 import v2 as v2

from aries.contracts import ContractError

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "a09-p2-derived-e23-20261116-v1"
REAL_MANIFEST = "1bdbe09258d5e686be0da25bd68a61bfb7b7036a8756207ca55770f3283e3341"
DRIFT = "demo/s51/presentation.py"


# -- regra pura ---------------------------------------------------------------


def test_rule_accepts_only_identity_or_approved_exact_swaps(monkeypatch):
    recorded = {"a.py": "1" * 64, "b.py": "2" * 64}
    monkeypatch.setitem(compat.HISTORICAL_SOFTWARE, "m" * 64, {"a.py": ("1" * 64, "3" * 64)})
    rule = compat.software_compatible
    assert rule("x" * 64, recorded, dict(recorded))  # igualdade exata, qualquer manifesto
    assert rule("m" * 64, recorded, {"a.py": "3" * 64, "b.py": "2" * 64})
    assert not rule("x" * 64, recorded, {"a.py": "3" * 64, "b.py": "2" * 64})  # outro manifesto
    assert not rule("m" * 64, recorded, {"a.py": "4" * 64, "b.py": "2" * 64})  # outro hash novo
    assert not rule("m" * 64, recorded, {"a.py": "3" * 64, "b.py": "5" * 64})  # deriva extra
    assert not rule("m" * 64, recorded, {"a.py": "3" * 64})  # arquivo removido
    assert not rule("m" * 64, recorded, {**recorded, "a.py": "3" * 64, "c.py": "6" * 64})
    assert not rule("m" * 64, {**recorded, "a.py": "9" * 64}, {**recorded, "a.py": "3" * 64})


def test_table_is_pinned_to_the_real_record_and_current_files():
    assert set(compat.HISTORICAL_SOFTWARE) == {REAL_MANIFEST}
    swaps = compat.HISTORICAL_SOFTWARE[REAL_MANIFEST]
    assert set(swaps) == {DRIFT, "extensions/a09_consultative/derived.py"}
    for path, (_, new) in swaps.items():
        # Mudança futura em arquivo assinado volta a bloquear, até nova entrada aprovada.
        assert sha256((ROOT / path).read_bytes()).hexdigest() == new, path
    assert "a09_consultative_compat" not in {Path(p).parts[1] for p in derived.implementation()}


def test_presentation_drift_is_inert_for_a09():
    """A única diferença de AST aprovada é ``SERVED_CONDITIONS``, que ninguém lê."""
    tree = ast.parse((ROOT / DRIFT).read_text(encoding="utf-8"))
    assigned = {
        t.id
        for node in tree.body
        if isinstance(node, ast.Assign)
        for t in node.targets
        if isinstance(t, ast.Name)
    }
    assert "SERVED_CONDITIONS" in assigned

    def reads(path: Path) -> bool:
        # Leitura no código (nome, atributo ou importação), não em comentários ou textos.
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Name) and node.id == "SERVED_CONDITIONS":
                if isinstance(node.ctx, ast.Load):
                    return True
            elif isinstance(node, ast.Attribute) and node.attr == "SERVED_CONDITIONS":
                return True
            elif isinstance(node, ast.ImportFrom) and any(
                a.name == "SERVED_CONDITIONS" for a in node.names
            ):
                return True
        return False

    readers = [
        path
        for folder in ("demo", "extensions", "src", "scripts", "tests")
        for path in (ROOT / folder).rglob("*.py")
        if path.name != Path(__file__).name and reads(path)
    ]
    assert readers == []


# -- registro sintético com deriva simulada -----------------------------------


@pytest.fixture
def drifted(packages, monkeypatch):
    """Registro íntegro, gravado com o software corrente, depois um arquivo 'muda'."""
    p = packages
    sources = sources_for(p)
    out = p.root / "a09-hist"
    package = persist(derive(sources, lambda: p.now), out, sources)
    manifest_sha = package["receipt"]["manifest_sha256"]
    recorded = package["manifest.json"]["software"]
    current = {**recorded, DRIFT: "f" * 64}
    monkeypatch.setattr(derived, "implementation", lambda: dict(current))
    return p, sources, out, manifest_sha, recorded, package


def _approve(monkeypatch, manifest_sha, recorded, new="f" * 64):
    monkeypatch.setitem(compat.HISTORICAL_SOFTWARE, manifest_sha, {DRIFT: (recorded[DRIFT], new)})


def test_drift_blocks_without_approval_and_reopens_with_exact_approval(drifted, monkeypatch):
    p, sources, out, manifest_sha, recorded, package = drifted
    before = snapshot(out)
    with pytest.raises(ContractError, match="A09P2_MANIFEST_INVALID"):
        reopen_derived(out)
    _approve(monkeypatch, manifest_sha, recorded)
    reopened = reopen_derived(out)
    assert snapshot(out) == before  # bytes do registro intactos
    for name in (*RECORD_FILES.values(), "index.json", "manifest.json", "s34-assessments.json"):
        assert reopened[name] == package[name]
    counts = reopened["manifest.json"]["counts"]
    assert counts["assessments"] == 46
    assert counts["conditions"][C1V2]["s34_scores"] == {}
    assert reopened["manifest.json"]["alert_authorized"] is False
    for condition in (C0, C1V2):
        for record in reopened[RECORD_FILES[condition]]["records"]:
            assert record["assessment"]["alert_authorized"] is False
            if condition == C1V2:
                assert record["assessment"]["score"] is None
                assert record["s34_record_id"] is None


def test_wrong_hash_other_manifest_or_extra_drift_still_refused(drifted, monkeypatch):
    p, sources, out, manifest_sha, recorded, _ = drifted
    _approve(monkeypatch, manifest_sha, recorded, new="e" * 64)
    with pytest.raises(ContractError, match="A09P2_MANIFEST_INVALID"):
        reopen_derived(out)
    monkeypatch.delitem(compat.HISTORICAL_SOFTWARE, manifest_sha)
    _approve(monkeypatch, "0" * 64, recorded)  # aprovação de outro manifesto
    with pytest.raises(ContractError, match="A09P2_MANIFEST_INVALID"):
        reopen_derived(out)
    _approve(monkeypatch, manifest_sha, recorded)
    other = next(k for k in recorded if k != DRIFT)
    unknown = {**recorded, DRIFT: "f" * 64, other: "d" * 64}  # produtor desconhecido
    monkeypatch.setattr(derived, "implementation", lambda: dict(unknown))
    with pytest.raises(ContractError, match="A09P2_MANIFEST_INVALID"):
        reopen_derived(out)


def test_tampering_still_refused_under_approved_compatibility(drifted, monkeypatch):
    p, sources, out, manifest_sha, recorded, _ = drifted
    _approve(monkeypatch, manifest_sha, recorded)
    reopen_derived(out)

    def forge_score(bundle):
        bundle["records"][0]["assessment"]["score"] = 0

    # Selo e recibo reconstruídos: manifesto muda de hash e perde a aprovação histórica.
    reseal(out, RECORD_FILES[C1V2], forge_score)
    with pytest.raises(ContractError):
        reopen_derived(out)
    raw = p.root / "a09-hist-raw"
    persist(derive(sources, lambda: p.now), raw, sources)
    (raw / RECORD_FILES[C0]).write_bytes(
        (raw / RECORD_FILES[C0]).read_bytes().replace(b'"S34_COMPATIBLE"', b'"NOT_RELEVANT"', 1)
    )
    with pytest.raises(ContractError, match="A09P2_PACKAGE_INTEGRITY"):
        reopen_derived(raw)
    extra = p.root / "a09-hist-extra"
    persist(derive(sources, lambda: p.now), extra, sources)
    _approve(monkeypatch, unseal(extra / "receipt.json")["manifest_sha256"], recorded)
    reopen_derived(extra)
    save(extra / "notes.json", {"x": 1})
    with pytest.raises(ContractError, match="A09P2_PACKAGE_INTEGRITY"):
        reopen_derived(extra)


def test_current_rights_still_gate_display_and_portal_queue(drifted, monkeypatch):
    p, sources, out, manifest_sha, recorded, _ = drifted
    _approve(monkeypatch, manifest_sha, recorded)
    assert len(availability(out, sources, lambda: p.now)) == 46
    late = p.now + timedelta(hours=2)  # autorizações autorais expiram em 1 h
    with pytest.raises(ContractError):
        availability(out, sources, lambda: late)
    portal = A09Presentation(out, sources, manifest_sha, clock=lambda: p.now)
    for condition in (C0, C1V2):
        queue = portal.queue(condition)
        assert queue["manifest_sha256"] == manifest_sha
        assert len(queue["items"]) == 23
    with pytest.raises(ContractError, match="A09P3_MANIFEST_MISMATCH"):
        A09Presentation(out, sources, "0" * 64, clock=lambda: p.now).queue(C0)
    expired = A09Presentation(out, sources, manifest_sha, clock=lambda: late)
    with pytest.raises(ContractError):
        expired.queue(C0)


def test_new_derivations_still_require_exact_software(packages, monkeypatch):
    p = packages
    sources = sources_for(p)
    out = p.root / "a09-new"
    package = persist(derive(sources, lambda: p.now), out, sources)
    assert package["receipt"]["manifest_sha256"] not in compat.HISTORICAL_SOFTWARE
    current = {**package["manifest.json"]["software"], DRIFT: "f" * 64}
    monkeypatch.setattr(derived, "implementation", lambda: dict(current))
    with pytest.raises(ContractError, match="A09P2_MANIFEST_INVALID"):
        reopen_derived(out)


# -- registro real, somente leitura --------------------------------------------


@pytest.mark.skipif(not REAL.is_dir(), reason="registro privado A09-P2 ausente (CI)")
def test_real_record_reopens_read_only_on_current_main(monkeypatch):
    monkeypatch.chdir(ROOT)
    before = snapshot(REAL)
    package = reopen_derived(REAL)
    assert snapshot(REAL) == before
    assert package["receipt"]["manifest_sha256"] == REAL_MANIFEST
    counts = package["manifest.json"]["counts"]
    assert counts["assessments"] == 46
    assert counts["conditions"][C0]["routing"] == {
        "ABSTAINED": 5,
        "NOT_RELEVANT": 7,
        "S34_COMPATIBLE": 11,
    }
    assert counts["conditions"][C0]["s34_scores"] == {"1": 11}
    assert counts["conditions"][C1V2]["routing"] == {
        "INCOMPLETE": 6,
        "NEEDS_HUMAN_REVIEW": 1,
        "NOT_RELEVANT": 9,
        "PROCESSING_ERROR": 7,
    }
    assert counts["conditions"][C1V2]["s34_scores"] == {}
    assert package["manifest.json"]["alert_authorized"] is False
    assert package["manifest.json"]["scientific_evaluation"] == "NOT_PERFORMED"
