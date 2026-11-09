"""Trusted physical gate for one supervised C1 session on the fixed private GCE VM."""

from __future__ import annotations

import hashlib
import shlex
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_gcp.config import Settings
from s37_gcp.transport import HttpTransport, readiness
from s39_p.storage import private, unseal
from s42_p.cloud import (
    INSTANCE,
    PROJECT,
    ZONE,
    GCloud,
    firewall_fingerprint,
    identity,
    validate_ssh_keypair,
)

from aries.classification.contracts import instant_from_json, object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from .authorization import GCP_RETENTION, GCP_TARGET

SESSION_SCHEMA = "s51-protocol-a-c1-gcp-session-evidence-v1"
RUNTIME_SCHEMA = "s51-protocol-a-c1-gcp-runtime-evidence-v1"

GUEST_PROBE = r"""import datetime,hashlib,json,pathlib,subprocess,sys
MODEL=pathlib.Path("/opt/aries/models/gpt-oss-20b-MXFP4.gguf")
BINARY=pathlib.Path("/opt/aries/llama.cpp/build/bin/llama-server")
def run(args):
 return subprocess.check_output(args,stderr=subprocess.DEVNULL,timeout=20).decode().strip()
def digest(path):
 with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()
session_id,challenge,mode=sys.argv[1:]
properties=run(["systemctl","show","aries-llm","-p","MainPID","-p","ActiveState","-p","User","-p","Group","-p","NoNewPrivileges","-p","PrivateTmp","-p","ProtectHome","-p","ProtectSystem","-p","StandardOutput","-p","StandardError","-p","Restart"])
service=dict(line.split("=",1) for line in properties.splitlines())
pid=int(service["MainPID"])
if pid<=0:raise ValueError("SERVICE_NOT_RUNNING")
raw=pathlib.Path(f"/proc/{pid}/cmdline").read_bytes()
args=[value.decode() for value in raw.split(b"\0") if value]
expected={"--host":"127.0.0.1","--port":"8080","--ctx-size":"32768","--threads":"8","--threads-batch":"8","--n-gpu-layers":"0","--parallel":"1","--alias":"gpt-oss-20b","--model":str(MODEL),"--api-key-file":"/etc/aries-llm/api-key"}
flags=all(args.count(key)==1 and args[args.index(key)+1]==value for key,value in expected.items()) and "--jinja" in args
allowed={"ActiveState":"active","User":"aries","Group":"aries","NoNewPrivileges":"yes","PrivateTmp":"yes","ProtectHome":"yes","ProtectSystem":"strict","StandardOutput":"null","StandardError":"null","Restart":"no"}
listeners=run(["ss","-H","-lntp","sport = :8080"]).splitlines()
socket_ok=len(listeners)==1 and listeners[0].split()[3]=="127.0.0.1:8080" and f"pid={pid}," in listeners[0]
key=pathlib.Path("/etc/aries-llm/api-key").stat(); model=MODEL.stat(); binary=BINARY.stat()
stat=pathlib.Path(f"/proc/{pid}/stat").read_text().split()
result={"schema":"s51-protocol-a-c1-gcp-guest-probe-v1","session_id":session_id,"challenge":challenge,"observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"safe":flags and socket_ok and all(service.get(k)==v for k,v in allowed.items()) and key.st_uid==0 and key.st_mode&0o777==0o640,"pid":pid,"process_start_ticks":stat[21],"arguments_sha256":hashlib.sha256(raw).hexdigest(),"runtime_identity":digest(pathlib.Path(f"/proc/{pid}/exe")),"model_size":model.st_size,"model_witness":[model.st_ino,model.st_size,model.st_mtime_ns],"binary_witness":[binary.st_ino,binary.st_size,binary.st_mtime_ns],"runtime_commit":run(["git","-C","/opt/aries/llama.cpp","rev-parse","HEAD"]),"listener_host":"127.0.0.1","listener_port":8080,"model_alias":"gpt-oss-20b"}
if mode=="full":result["model_identity"]=digest(MODEL)
print(json.dumps(result,sort_keys=True,separators=(",",":")))
"""


def guest_probe_command(session_id: str, challenge: str, *, full: bool) -> str:
    """Return one fixed read-only probe; document text is never an argument."""
    return " ".join(
        (
            "sudo -n python3 -c",
            shlex.quote(GUEST_PROBE),
            shlex.quote(session_id),
            shlex.quote(challenge),
            "full" if full else "quick",
        )
    )


def _validate_session(session: dict[str, Any], execution: dict[str, Any], now: datetime) -> None:
    object_fields(
        session,
        {
            "schema",
            "session_id",
            "created_at",
            "expires_at",
            "challenge",
            "challenge_sha256",
            "target",
            "ssh_key_path",
            "ssh_public_key_sha256",
            "known_hosts_path",
            "ssh_host_key_sha256",
            "api_key_path",
            "local_host",
            "local_port",
            "remote_host",
            "remote_port",
            "tunnel_pid",
            "tunnel_start_ticks",
            "tunnel_arguments_sha256",
            "supervisor_state",
            "watchdog_state",
            "shutdown_guard",
            "shutdown_plan_sha256",
            "watchdog_lease_sha256",
            "retention",
        },
    )
    created = instant_from_json(session["created_at"])
    expires = instant_from_json(session["expires_at"])
    challenge = session["challenge"]
    if (
        session["schema"] != SESSION_SCHEMA
        or session["session_id"] != execution["session_id"]
        or not isinstance(challenge, str)
        or len(challenge) < 32
        or hashlib.sha256(challenge.encode()).hexdigest() != execution["challenge_sha256"]
        or session["challenge_sha256"] != execution["challenge_sha256"]
        or session["target"] != GCP_TARGET
        or session["ssh_public_key_sha256"] != execution["ssh_public_key_sha256"]
        or session["ssh_host_key_sha256"] != execution["ssh_host_key_sha256"]
        or session["tunnel_arguments_sha256"] != execution["tunnel_arguments_sha256"]
        or session["local_host"] != "127.0.0.1"
        or type(session["local_port"]) is not int
        or not 1 <= session["local_port"] <= 65535
        or session["remote_host"] != "127.0.0.1"
        or session["remote_port"] != 8080
        or session["supervisor_state"] != "SESSION_OPEN"
        or session["watchdog_state"] != "ARMED"
        or session["shutdown_guard"] != "INDEPENDENT"
        or session["shutdown_plan_sha256"] != execution["shutdown_plan_sha256"]
        or session["watchdog_lease_sha256"] != execution["watchdog_lease_sha256"]
        or session["retention"] != GCP_RETENTION
        or created > now
        or expires <= now
        or expires <= created
        or created < instant_from_json(execution["received_at"])
        or expires > instant_from_json(execution["expires_at"])
    ):
        raise ContractError("S51_C1_GCP_SESSION_EVIDENCE_INVALID")


def _verify_tunnel(session: dict[str, Any]) -> None:
    pid = session["tunnel_pid"]
    if type(pid) is not int or pid <= 0:
        raise ContractError("S51_C1_GCP_TUNNEL_INVALID")
    try:
        fields = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").split()
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        raise ContractError("S51_C1_GCP_TUNNEL_INVALID") from None
    args = [value.decode("utf-8", errors="strict") for value in raw.split(b"\0") if value]
    required = {
        INSTANCE,
        f"--project={PROJECT}",
        f"--zone={ZONE}",
        "--tunnel-through-iap",
        "--strict-host-key-checking=yes",
        f"--ssh-key-file={session['ssh_key_path']}",
        f"--ssh-flag=-oUserKnownHostsFile={session['known_hosts_path']}",
        "-N",
        "-L",
        f"127.0.0.1:{session['local_port']}:127.0.0.1:8080",
    }
    if (
        len(fields) <= 21
        or fields[21] != session["tunnel_start_ticks"]
        or hashlib.sha256(raw).hexdigest() != session["tunnel_arguments_sha256"]
        or not required <= set(args)
        or any(value.startswith(("http://", "https://", "ssh://")) for value in args)
    ):
        raise ContractError("S51_C1_GCP_TUNNEL_INVALID")


def validate_gcp_runtime_evidence(evidence: dict[str, Any], execution: dict[str, Any]) -> None:
    object_fields(
        evidence,
        {
            "schema",
            "verified",
            "session_id",
            "challenge_sha256",
            "target",
            "instance_state",
            "firewall_sha256",
            "ssh_public_key_sha256",
            "ssh_host_key_sha256",
            "tunnel_arguments_sha256",
            "guest_observed_at_utc",
            "pid",
            "process_start_ticks",
            "arguments_sha256",
            "runtime_identity",
            "model_identity",
            "model_witness",
            "binary_witness",
            "listener_host",
            "listener_port",
            "model_alias",
            "health_verified",
            "process_identity",
        },
    )
    expected_process = fingerprint(
        {
            "session_id": evidence["session_id"],
            "pid": evidence["pid"],
            "process_start_ticks": evidence["process_start_ticks"],
            "arguments_sha256": evidence["arguments_sha256"],
            "runtime_identity": evidence["runtime_identity"],
            "model_identity": evidence["model_identity"],
            "model_witness": evidence["model_witness"],
            "binary_witness": evidence["binary_witness"],
        }
    )
    observed = instant_from_json(evidence["guest_observed_at_utc"])
    received = instant_from_json(execution["received_at"])
    expires = instant_from_json(execution["expires_at"])
    witnesses_valid = all(
        isinstance(witness, list)
        and len(witness) == 3
        and all(type(value) is int and value > 0 for value in witness)
        for witness in (evidence["model_witness"], evidence["binary_witness"])
    )
    if (
        evidence["schema"] != RUNTIME_SCHEMA
        or evidence["verified"] is not True
        or evidence["session_id"] != execution["session_id"]
        or evidence["challenge_sha256"] != execution["challenge_sha256"]
        or evidence["target"] != GCP_TARGET
        or evidence["instance_state"] != "RUNNING"
        or evidence["firewall_sha256"] != execution["firewall_sha256"]
        or evidence["ssh_public_key_sha256"] != execution["ssh_public_key_sha256"]
        or evidence["ssh_host_key_sha256"] != execution["ssh_host_key_sha256"]
        or evidence["tunnel_arguments_sha256"] != execution["tunnel_arguments_sha256"]
        or observed < received
        or observed >= expires
        or type(evidence["pid"]) is not int
        or evidence["pid"] <= 0
        or not isinstance(evidence["process_start_ticks"], str)
        or not evidence["process_start_ticks"].isdigit()
        or not witnesses_valid
        or evidence["arguments_sha256"] != execution["runtime_arguments_sha256"]
        or evidence["runtime_identity"] != execution["runtime_identity"]
        or evidence["model_identity"] != execution["model_identity"]
        or evidence["listener_host"] != "127.0.0.1"
        or evidence["listener_port"] != 8080
        or evidence["model_alias"] != "gpt-oss-20b"
        or evidence["health_verified"] is not True
        or evidence["process_identity"] != expected_process
    ):
        raise ContractError("S51_C1_GCP_RUNTIME_EVIDENCE_INVALID")


def verify_gcp_runtime(
    execution: dict[str, Any],
    session_path: Path,
    *,
    expected_process_identity: str | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Query the fixed VM through strict IAP/SSH; callers cannot inject evidence."""
    now = clock()
    session = unseal(private(session_path))
    _validate_session(session, execution, now)
    known_hosts = Path(session["known_hosts_path"])
    if not known_hosts.is_file() or known_hosts.is_symlink():
        raise ContractError("S51_C1_GCP_CHANNEL_IDENTITY_MISMATCH")
    ssh_identity = validate_ssh_keypair(Path(session["ssh_key_path"]))
    if (
        ssh_identity != session["ssh_public_key_sha256"]
        or file_hash(known_hosts) != session["ssh_host_key_sha256"]
    ):
        raise ContractError("S51_C1_GCP_CHANNEL_IDENTITY_MISMATCH")
    _verify_tunnel(session)

    cloud = GCloud()
    instance = cloud.describe(30)
    if identity(instance) != "RUNNING" or cloud.operations(30):
        raise ContractError("S51_C1_GCP_INSTANCE_NOT_READY")
    firewall = firewall_fingerprint(cloud.firewall(30))
    if firewall != execution["firewall_sha256"]:
        raise ContractError("S51_C1_GCP_FIREWALL_MISMATCH")
    full = expected_process_identity is None
    command = cloud.ssh(Path(session["ssh_key_path"])) + [
        f"--ssh-flag=-oUserKnownHostsFile={known_hosts}",
        "--command=" + guest_probe_command(session["session_id"], session["challenge"], full=full),
    ]
    guest = cloud.commands.run(command, 180 if full else 30)
    if (
        guest.get("schema") != "s51-protocol-a-c1-gcp-guest-probe-v1"
        or guest.get("session_id") != session["session_id"]
        or guest.get("challenge") != session["challenge"]
        or guest.get("safe") is not True
        or guest.get("runtime_commit") != "d81235049384534c167caea52b85a694f6103d14"
        or guest.get("model_size") != 12_109_566_624
    ):
        raise ContractError("S51_C1_GCP_GUEST_IDENTITY_MISMATCH")

    model_identity = guest.get("model_identity", execution["model_identity"])
    readiness(
        HttpTransport(
            Settings(endpoint=f"http://127.0.0.1:{session['local_port']}"),
            Path(session["api_key_path"]),
        ),
        Settings(endpoint=f"http://127.0.0.1:{session['local_port']}"),
    )
    evidence = {
        "schema": RUNTIME_SCHEMA,
        "verified": True,
        "session_id": session["session_id"],
        "challenge_sha256": session["challenge_sha256"],
        "target": GCP_TARGET,
        "instance_state": "RUNNING",
        "firewall_sha256": firewall,
        "ssh_public_key_sha256": ssh_identity,
        "ssh_host_key_sha256": session["ssh_host_key_sha256"],
        "tunnel_arguments_sha256": session["tunnel_arguments_sha256"],
        "guest_observed_at_utc": guest["observed_at_utc"],
        "pid": guest["pid"],
        "process_start_ticks": guest["process_start_ticks"],
        "arguments_sha256": guest["arguments_sha256"],
        "runtime_identity": guest["runtime_identity"],
        "model_identity": model_identity,
        "model_witness": guest["model_witness"],
        "binary_witness": guest["binary_witness"],
        "listener_host": guest["listener_host"],
        "listener_port": guest["listener_port"],
        "model_alias": guest["model_alias"],
        "health_verified": True,
        "process_identity": fingerprint(
            {
                "session_id": session["session_id"],
                "pid": guest["pid"],
                "process_start_ticks": guest["process_start_ticks"],
                "arguments_sha256": guest["arguments_sha256"],
                "runtime_identity": guest["runtime_identity"],
                "model_identity": model_identity,
                "model_witness": guest["model_witness"],
                "binary_witness": guest["binary_witness"],
            }
        ),
    }
    validate_gcp_runtime_evidence(evidence, execution)
    if (
        expected_process_identity is not None
        and evidence["process_identity"] != expected_process_identity
    ):
        raise ContractError("S51_C1_GCP_RUNTIME_CHANGED_BEFORE_TRANSPORT")
    return evidence
