"""S26: reabertura offline histórica e auditoria privada, sem regeneração.\n\nExecutar na raiz com PYTHONPATH=src; saída opcional exclusiva 0600.\n"""

import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import aries.calibration_selection as cs
import aries.calibration_selection.selector as sel
import aries.provisional_labeling.contracts as pc
import aries.reviewer_presentation as rp
from aries.annotation.response_io import read_private
from aries.annotation.selection import analyze_pool
from aries.annotation_packages.workflow import Inputs
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.contracts import governance
from aries.provisional_labeling.verification import verify_request
from aries.provisional_labeling.workflow import load_source

ROOT = Path.cwd()


def forbidden(*a, **k):
    raise RuntimeError("S26_FORBIDDEN")


socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = (
    forbidden
)

cs.select = cs.choose = sel.choose = pc.build_request = rp.build = forbidden
inputs = Inputs(
    Path("data/s16-pool-v1"),
    tuple(map(Path, ["data/s17-pubmed-v4", "data/s17-ecdc-v4", "data/s18-pubmed-v1"])),
    Path("data/s19-ecdc-v2"),
    Path("data/s20-feasibility-v1.json"),
    Path("data/s21-calibration-selection-v2"),
)
source = load_source(
    Path("data/s22-annotation-packages-v2"),
    inputs,
    Path("data/s23-preannotation-checkpoint-v1"),
    Path("data/s24-s23-release-decision-v1/rejected-checkpoint.json"),
    Path("data/s24-reviewer-presentation-v1"),
)


# Original layout verifier in exact recorded software snapshot; never mutate old receipts.
def layout(path, names):
    sw = read_private(path / "software.json")
    assert fingerprint(sw["files"]) == sw["tree_sha256"]
    with TemporaryDirectory(prefix="aries-s25-verify-") as d:
        root = Path(d)
        for n, h in sw["files"].items():
            rel = Path(n)
            assert rel.parts[0] in {"src", "config"} and ".." not in rel.parts
            b = (ROOT / rel).read_bytes()
            assert sha256(b).hexdigest() == h
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b)
        code = "import sys;from pathlib import Path;from aries.annotation.response_io import verify_files;verify_files(Path(sys.argv[1]),set(sys.argv[2:]))"
        subprocess.run(
            [sys.executable, "-c", code, str(path.absolute()), *names],
            cwd=root,
            env={
                "PATH": os.defpath,
                "PYTHONPATH": str(root / "src"),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            check=True,
            capture_output=True,
        )


for slot in "AB":
    paths = [
        Path(f"data/s25-machine-input-{slot}-v1"),
        Path(f"data/s25-machine-input-replay-{slot}-v1"),
    ]
    for path in paths:
        layout(path, {"request.json"})
        verify_request(read_private(path / "request.json"), source, f"machine-pass-{slot}")
    assert (paths[0] / "request.json").read_bytes() == (paths[1] / "request.json").read_bytes()
gov = Path("data/s25-machine-governance-v1")
layout(gov, {"governance.json"})
assert read_private(gov / "governance.json") == governance(source)
assert len(source.context.view.candidates) == 702
view = source.context.view
eligible, _, _, _ = analyze_pool(
    view.candidates, view.documents, view.raws, publication_gates=view.publication_gates
)
assert len(eligible) == 103
selection = source.context.selection
assert selection["selected_count"] == 60
assert len({fingerprint(x["prepared"]) for x in selection["selected"]}) == 60
assert len({x["component_sha256"] for x in selection["selected"]}) == 60
assert selection["achieved_source_margins"] == {"pubmed": 36, "ecdc_news": 24}
assert selection["achieved_acquisition_stratum_margins"] == {
    "amr_enriched": 21,
    "hard_negative": 18,
    "random_source": 15,
    "boundary": 6,
}
assert (
    read_private(Path("data/s24-reviewer-presentation-v1/checkpoint.json"))["status"] == "PENDING"
)
files = [
    p
    for p in Path("data").rglob("*")
    if p.is_file()
    and p.name != "README.md"
    and not p.name.startswith("s26-")
    and not any(part.startswith("s26-") for part in p.parts)
]
inventory = {str(p): sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
dbs = []
for p in files:
    if p.read_bytes()[:16] == b"SQLite format 3\0":
        with sqlite3.connect(p.absolute().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        dbs.append(p)


before = read_private(Path("data/s26-history-before-v1.json"))
assert fingerprint(before["files"]) == before["sha256"]
assert inventory == before["files"]
assert (
    subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    == "1273cc41225cb56c43c9c6d2863630792148e3f4"
)
assert not subprocess.check_output(["git", "diff", "--cached", "--name-only"])
assert subprocess.check_output(["git", "ls-files", "data"], text=True).splitlines() == [
    "data/README.md"
]
# Historical source/config byte preservation, including scientific contracts/evaluator.
sw = read_private(Path("data/s25-machine-input-A-v1/software.json"))
assert all(sha256(Path(n).read_bytes()).hexdigest() == h for n, h in sw["files"].items())
assert not list(Path("data").glob("s25-*/response.json"))
assert not list(Path("data").glob("s26-*/response.json"))
assert not list(Path("data").glob("s26-*/runs.json"))
items = source.packages["reviewer-A"]["items"]
private = set()
for item in items:
    private.add(item["example_id"])
    for key in ("prepared_id", "snapshot_sha256", "source_document_id", "source_document_version"):
        private.add(item["prepared"][key])
    for key in ("normalized_title", "prepared_text"):
        if item[key] and len(item[key]) >= 12:
            private.add(item[key])
            private.add(json.dumps(item[key], ensure_ascii=True)[1:-1])
for row in selection["selected"]:
    private.add(row["component_sha256"])
public = (
    subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"])
    .decode()
    .split("\0")
)

patterns = [
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    rb"gh[pousr]_[A-Za-z0-9]{30,}",
    rb"AKIA[0-9A-Z]{16}",
    rb"sk-[A-Za-z0-9]{32,}",
]
leaks = []
for name in filter(None, public):
    p = Path(name)
    if not p.is_file():
        continue
    content = p.read_bytes()
    if any(v.encode() in content for v in private) or any(
        re.search(pattern, content) for pattern in patterns
    ):
        leaks.append(name)
assert not leaks, "PRIVATE_SCAN_FAILED"
new = [p for p in Path("data").rglob("*") if p.is_file() and ("s26-" in str(p))]
for p in new:
    assert not p.is_symlink() and p.stat().st_mode & 0o777 == 0o600
    assert subprocess.run(["git", "check-ignore", "-q", str(p)], check=False).returncode == 0
report = {
    "status": "S26_HISTORICAL_AUDIT_VERIFIED",
    "historical_files_unchanged": len(files),
    "s25_source_config_unchanged": len(sw["files"]),
    "sqlite_integrity_ok": len(dbs),
    "pool_materialized": 702,
    "eligible_count": 103,
    "selected_count": 60,
    "components": 60,
    "source_margins": selection["achieved_source_margins"],
    "acquisition_margins": selection["achieved_acquisition_stratum_margins"],
    "requests_replay_equal": True,
    "s24": "PENDING",
    "ready_for_human_annotation": "NO",
    "real_machine_labels": 0,
    "private_leaks_found": 0,
    "staged": 0,
    "network": "BLOCKED_IN_VERIFICATION",
    "real_benchmark": "NOT_EXECUTED",
}
print(json.dumps(report))
if len(sys.argv) > 1:
    from aries.annotation.workflow import write_artifact

    write_artifact(Path(sys.argv[1]), report)
