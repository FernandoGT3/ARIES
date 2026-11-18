"""Execução agendada da D4-S: um disparo, um slot, no máximo uma execução D4.

Ordem: perfil → trava exclusiva não bloqueante → diário (abandonos, ``MISSED``, slot já
concluído) → diretório exclusivo → ``d4_monitoring.cycle.run`` com ``max_cycles = 1`` →
``COMPLETED``/``FAILED``/``INTERRUPTED`` com o próximo slot → liberação da trava.

O disparo do systemd (calendário, recuperação ``Persistent=true`` ou ``systemctl start``)
é só um pedido de verificação: quem decide qual slot executar é o diário da aplicação.
``INVOCATION_ID`` identifica a invocação da unidade, não prova disparo pelo calendário.
"""

from __future__ import annotations

import fcntl
import os
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from d4_monitoring.cycle import run as d4_run_default
from s39_p.storage import private

from aries.collection import CollectionError
from aries.contracts import ContractError

from .journal import TERMINAL, ScheduleJournal
from .profile import Profile, load_profile
from .slots import parse_slot, slot_key

ORIGINS = ("MANUAL", "SYSTEMD_UNIT", "SIMULATED")
# Até este atraso o disparo conta como pontual; acima, como recuperação.
GRACE = timedelta(minutes=30)
JOURNAL = "schedule.sqlite3"
LOCK = "d4s.lock"
SUMMARY_SCHEMA = "d4-schedule-invocation-v1"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def acquire(path: Path) -> int | None:
    """Trava exclusiva não bloqueante; o núcleo a libera se o processo morrer."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def release(fd: int) -> None:
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _code(error: BaseException) -> str:
    # Só códigos estáveis; mensagens livres poderiam carregar caminhos ou conteúdo.
    if isinstance(error, ContractError | CollectionError) and str(error).isupper():
        return str(error).split()[0]
    return type(error).__name__


def invoke(
    value: Mapping[str, Any],
    *,
    origin: str = "MANUAL",
    clock: Callable[[], datetime] = utc_now,
    environ: Mapping[str, str] | None = None,
    d4_run: Callable[..., dict[str, Any]] = d4_run_default,
    d4_options: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Executa um disparo; devolve um resumo sem conteúdo documental."""
    if origin not in ORIGINS:
        raise ContractError("D4S_ORIGIN")
    environ = os.environ if environ is None else environ
    invocation_id = environ.get("INVOCATION_ID") or None
    if origin == "SYSTEMD_UNIT" and invocation_id is None:
        raise ContractError("D4S_SYSTEMD_ORIGIN_WITHOUT_INVOCATION_ID")
    profile = load_profile(value)
    state = profile.state_dir
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    journal = ScheduleJournal(state / JOURNAL)
    now = clock()
    latest, following = profile.calendar.latest(now), profile.calendar.next(now)
    base = {
        "origin": origin,
        "invocation_id": invocation_id,
        "profile_sha256": profile.sha256,
    }
    summary: dict[str, Any] = {
        "schema": SUMMARY_SCHEMA,
        "slot": slot_key(latest),
        "next_slot": slot_key(following),
        "origin": origin,
        "invocation_id": invocation_id,
        # Nenhum caminho do código marca disparo pelo calendário como verificado:
        # isso exige correlação externa (journald e LastTriggerUSec do timer).
        "calendar_trigger": "UNVERIFIED",
        "missed": [],
        "abandoned": [],
        "alert_authorized": False,
        "notifications": 0,
    }
    fd = acquire(state / LOCK)
    if fd is None:
        journal.append(
            slot=slot_key(latest),
            event="SKIPPED_STATE_LOCKED",
            at=now.isoformat(),
            next_slot=slot_key(following),
            **base,
        )
        return {**summary, "event": "SKIPPED_STATE_LOCKED"}
    try:
        return _locked(
            profile, journal, now, latest, following, base, summary, clock, d4_run, d4_options
        )
    finally:
        release(fd)


def _locked(
    profile: Profile,
    journal: ScheduleJournal,
    now: datetime,
    latest: datetime,
    following: datetime,
    base: dict[str, Any],
    summary: dict[str, Any],
    clock: Callable[[], datetime],
    d4_run: Callable[..., dict[str, Any]],
    d4_options: Mapping[str, Any] | None,
) -> dict[str, Any]:
    events = journal.events()
    at, slot, nxt = now.isoformat(), slot_key(latest), slot_key(following)
    # Com a trava em mãos, STARTED sem desfecho é execução morta (SIGKILL, queda de energia).
    closed = {e["execution_id"] for e in events if e["event"] in TERMINAL}
    for event in events:
        if event["event"] == "STARTED" and event["execution_id"] not in closed:
            journal.append(
                slot=event["slot"],
                event="ABANDONED",
                execution_id=event["execution_id"],
                at=at,
                output=event["output"],
                **base,
            )
            summary["abandoned"].append(event["slot"])
    if events:
        horizon = max(parse_slot(e["slot"]) for e in events)
        if latest < horizon:
            journal.append(
                slot=slot, event="SKIPPED_CLOCK_REGRESSION", at=at, next_slot=nxt, **base
            )
            return {**summary, "event": "SKIPPED_CLOCK_REGRESSION"}
        for missed in profile.calendar.between(horizon, latest):
            journal.append(slot=slot_key(missed), event="MISSED", at=at, **base)
            summary["missed"].append(slot_key(missed))
    if any(e["event"] == "COMPLETED" and e["slot"] == slot for e in events):
        journal.append(slot=slot, event="SKIPPED_SLOT_DONE", at=at, next_slot=nxt, **base)
        return {**summary, "event": "SKIPPED_SLOT_DONE"}
    lateness = int((now - latest).total_seconds())
    kind = "ON_TIME" if now - latest <= GRACE else "RECOVERY"
    execution_id = str(uuid4())
    runs = profile.runs_dir
    runs.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = private(runs / f"{latest:%Y%m%dT%H%M%z}--{execution_id}")
    relative = str(output.relative_to(Path.cwd()))
    run_fields = {"execution_id": execution_id, "kind": kind, "output": relative, **base}
    summary.update(execution_id=execution_id, kind=kind, lateness_seconds=lateness, output=relative)
    journal.append(
        slot=slot, event="STARTED", at=at, detail={"lateness_seconds": lateness}, **run_fields
    )
    try:
        report = d4_run(
            profile.d4,
            profile.state_dir,
            output,
            clock=clock,
            sleep=lambda _: None,
            **dict(d4_options or {}),
        )
    except KeyboardInterrupt:
        journal.append(
            slot=slot, event="INTERRUPTED", at=clock().isoformat(), next_slot=nxt, **run_fields
        )
        raise
    except Exception as error:
        code = _code(error)
        journal.append(
            slot=slot,
            event="FAILED",
            at=clock().isoformat(),
            next_slot=nxt,
            detail={"code": code},
            **run_fields,
        )
        return {**summary, "event": "FAILED", "code": code}
    cycle = report["cycles"][0]
    detail: dict[str, Any] = {
        "cycle_status": cycle["status"],
        "counts": cycle["counts"],
        "d4_run_id": report["run_id"],
    }
    if cycle["status"] == "ACQUISITION_FAILED":
        outcome = "FAILED"
        detail["code"] = "D4_ACQUISITION_FAILED"
    else:
        outcome = "COMPLETED"
    journal.append(
        slot=slot, event=outcome, at=clock().isoformat(), next_slot=nxt, detail=detail, **run_fields
    )
    return {**summary, "event": outcome, **detail}


def status(value: Mapping[str, Any], *, clock: Callable[[], datetime] = utc_now) -> dict[str, Any]:
    """Leitura do diário: estado final por slot e próximo slot; não adquire trava."""
    profile = load_profile(value)
    now = clock()
    path = profile.state_dir / JOURNAL
    events = ScheduleJournal(path).events() if path.is_file() else []
    slots: dict[str, str] = {}
    for event in events:
        current = slots.get(event["slot"])
        if current != "COMPLETED" and not event["event"].startswith("SKIPPED"):
            slots[event["slot"]] = event["event"]
    return {
        "schema": SUMMARY_SCHEMA,
        "timezone": profile.calendar.timezone,
        "on_calendar": profile.calendar.on_calendar(),
        "next_slot": slot_key(profile.calendar.next(now)),
        "events": len(events),
        "slots": dict(sorted(slots.items())),
        "last_event": events[-1]["event"] if events else None,
        "alert_authorized": False,
    }
