"""D4-S: agendamento segunda/quarta/sexta simulado; nada instalado no systemd."""

import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from d4_monitoring.cycle import reopen
from d4_scheduling import AUTHORED_FIXTURE, runner
from d4_scheduling import __main__ as cli
from d4_scheduling.journal import ScheduleJournal
from d4_scheduling.profile import load_profile
from d4_scheduling.runner import acquire, invoke, release, status
from d4_scheduling.slots import Calendar, slot_key
from d4_scheduling.units import expected, parse_calendar_output, render, systemd_calendar

from aries.contracts import ContractError

ROOT = Path(__file__).resolve().parents[1]
SP = ZoneInfo("America/Sao_Paulo")
FIXTURE = ROOT / AUTHORED_FIXTURE
STATE = Path("data/sched/state")


def local(text):
    return datetime.fromisoformat(text).replace(tzinfo=SP)


def clock(text):
    moment = local(text)
    return lambda: moment


def profile(**changes):
    value = json.loads((ROOT / "extensions/d4_scheduling/profile.example.json").read_text())
    value.update(state_dir="data/sched/state", runs_dir="data/sched/runs")
    d4 = changes.pop("d4", {})
    value["d4"].update(d4)
    value.update(changes)
    return value


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    target = tmp_path / AUTHORED_FIXTURE
    target.parent.mkdir(parents=True)
    target.write_bytes(FIXTURE.read_bytes())
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("INVOCATION_ID", raising=False)

    def forbidden(*args, **kwargs):
        pytest.fail("D4-S tentou rede, modelo, GCP ou notificação")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setattr("socket.socket.connect", forbidden)
    monkeypatch.setattr("socket.create_connection", forbidden)
    monkeypatch.setattr("smtplib.SMTP.__init__", forbidden)
    return tmp_path


def fire(when, value=None, **kwargs):
    kwargs.setdefault("origin", "SIMULATED")
    return invoke(value or profile(), clock=clock(when), **kwargs)


def journal():
    return ScheduleJournal(STATE / "schedule.sqlite3").events()


def events(name):
    return [e for e in journal() if e["event"] == name]


# -- calendário --------------------------------------------------------------------


def test_only_monday_wednesday_friday_at_the_configured_time():
    calendar = Calendar.parse("America/Sao_Paulo", "07:45")
    week = [local("2026-11-16T00:00") + timedelta(days=d) for d in range(7)]
    slots = [calendar.slot_on(day.date()) for day in week]
    assert [s and slot_key(s) for s in slots] == [
        "2026-11-16T07:45-03:00",
        None,
        "2026-11-18T07:45-03:00",
        None,
        "2026-11-20T07:45-03:00",
        None,
        None,
    ]
    assert calendar.on_calendar() == "Mon,Wed,Fri *-*-* 07:45:00 America/Sao_Paulo"


@pytest.mark.parametrize(
    ("now", "latest", "following"),
    [
        ("2026-11-16T09:00", "2026-11-16T08:00", "2026-11-18T08:00"),
        ("2026-11-18T07:59", "2026-11-16T08:00", "2026-11-18T08:00"),
        ("2026-11-20T08:00", "2026-11-20T08:00", "2026-11-23T08:00"),
        ("2026-11-22T23:59", "2026-11-20T08:00", "2026-11-23T08:00"),
        ("2026-12-31T12:00", "2026-12-30T08:00", "2027-01-01T08:00"),
    ],
)
def test_latest_and_next_slot_in_a_normal_week(now, latest, following):
    calendar = Calendar.parse("America/Sao_Paulo", "08:00")
    assert calendar.latest(local(now)) == local(latest)
    assert calendar.next(local(now)) == local(following)


def test_timezone_and_date_boundaries():
    calendar = Calendar.parse("America/Sao_Paulo", "08:00")
    # Sexta 02:00 UTC ainda é quinta 23:00 em São Paulo: o último slot é quarta.
    friday_utc = datetime(2026, 11, 20, 2, 0, tzinfo=timezone.utc)
    assert slot_key(calendar.latest(friday_utc)) == "2026-11-18T08:00-03:00"
    assert slot_key(calendar.next(friday_utc)) == "2026-11-20T08:00-03:00"
    assert calendar.next(friday_utc).astimezone(timezone.utc).hour == 11
    # Horário de verão histórico (2018): o deslocamento acompanha o fuso.
    dst = calendar.next(datetime(2018, 11, 5, 0, 0, tzinfo=timezone.utc))
    assert slot_key(dst) == "2018-11-05T08:00-02:00"
    with pytest.raises(ContractError, match="D4S_NAIVE_DATETIME"):
        calendar.latest(datetime(2026, 11, 18, 9, 0))


@pytest.mark.parametrize(
    ("zone", "value", "code"),
    [
        ("America/Sao_Paulo", "13:00", "D4S_TIME_NOT_MORNING"),
        ("America/Sao_Paulo", "04:59", "D4S_TIME_NOT_MORNING"),
        ("America/Sao_Paulo", "8:00", "D4S_TIME_FORMAT"),
        ("Mars/Olympus", "08:00", "D4S_TIMEZONE"),
    ],
)
def test_calendar_rejects_invalid_times(zone, value, code):
    with pytest.raises(ContractError, match=code):
        Calendar.parse(zone, value)


@pytest.mark.skipif(shutil.which("systemd-analyze") is None, reason="systemd-analyze ausente")
@pytest.mark.parametrize("value", ["06:30", "08:00", "11:15"])
def test_application_calendar_matches_systemd_analyze(value):
    calendar = Calendar.parse("America/Sao_Paulo", value)
    base = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    assert systemd_calendar(calendar, base, 12) == expected(calendar, base, 12)


LOCAL_OUTPUT = """\
  Original form: Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo
Normalized form: Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo
    Next elapse: Wed 2026-12-30 08:00:00 -03
       (in UTC): Wed 2026-12-30 11:00:00 UTC
       From now: 1 month 7 days left
   Iteration #2: Fri 2027-01-01 08:00:00 -03
       (in UTC): Fri 2027-01-01 11:00:00 UTC
       From now: 1 month 9 days left
   Iteration #3: Mon 2027-01-04 08:00:00 -03
       (in UTC): Mon 2027-01-04 11:00:00 UTC
       From now: 1 month 12 days left
"""
UTC_OUTPUT = """\
  Original form: Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo
Normalized form: Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo
    Next elapse: Wed 2026-12-30 11:00:00 UTC
       From now: 1 month 7 days left
   Iteration #2: Fri 2027-01-01 11:00:00 UTC
       From now: 1 month 9 days left
   Iteration #3: Mon 2027-01-04 11:00:00 UTC
       From now: 1 month 12 days left
"""
OCCURRENCES = [
    datetime(2026, 12, 30, 11, 0, tzinfo=timezone.utc),
    datetime(2027, 1, 1, 11, 0, tzinfo=timezone.utc),
    datetime(2027, 1, 4, 11, 0, tzinfo=timezone.utc),
]


@pytest.mark.parametrize("output", [LOCAL_OUTPUT, UTC_OUTPUT], ids=["local-zone", "utc-runner"])
def test_systemd_output_is_parsed_in_both_formats_without_duplicates(output):
    assert parse_calendar_output(output, 3) == OCCURRENCES
    calendar = Calendar.parse("America/Sao_Paulo", "08:00")
    base = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    assert parse_calendar_output(output, 3) == expected(calendar, base, 3)


@pytest.mark.parametrize(
    ("output", "iterations", "code"),
    [
        ("", 3, "D4S_SYSTEMD_OUTPUT_INCOMPLETE"),
        (
            "Normalized form: Mon *-*-* 08:00:00\n    Next elapse: never\n",
            1,
            "D4S_SYSTEMD_OUTPUT_INCOMPLETE",
        ),
        (UTC_OUTPUT, 4, "D4S_SYSTEMD_OUTPUT_INCOMPLETE"),
        (LOCAL_OUTPUT.replace("Iteration #3", "Iteration #4"), 3, "D4S_SYSTEMD_OUTPUT_ORDER"),
        ("       (in UTC): Wed 2026-12-30 11:00:00 UTC\n", 1, "D4S_SYSTEMD_OUTPUT_ORDER"),
        ("    Next elapse: Wed 2026-12-30 08:00:00 -03\n", 1, "D4S_SYSTEMD_OUTPUT_NOT_UTC"),
    ],
)
def test_missing_or_incomplete_systemd_output_is_refused(output, iterations, code):
    with pytest.raises(ContractError, match=code):
        parse_calendar_output(output, iterations)


@pytest.mark.skipif(shutil.which("systemd-analyze") is None, reason="systemd-analyze ausente")
@pytest.mark.parametrize("zone", ["UTC", "America/Sao_Paulo"])
def test_systemd_analyze_matches_in_utc_and_local_environments(monkeypatch, zone):
    real = subprocess.run

    def with_zone(*args, **kwargs):
        kwargs["env"] = {**kwargs["env"], "TZ": zone}
        return real(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", with_zone)
    for value in ("06:30", "08:00", "11:15"):
        calendar = Calendar.parse("America/Sao_Paulo", value)
        base = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
        assert systemd_calendar(calendar, base, 12) == expected(calendar, base, 12)


# -- perfil, direitos e limites ---------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"d4": {"mode": "LIVE_COLLECT"}}, "D4S_LIVE_COLLECT_FORBIDDEN"),
        ({"d4": {"max_cycles": 2}}, "D4S_ONE_CYCLE_PER_TRIGGER"),
        ({"d4": {"interval_seconds": 5}}, "D4S_ONE_CYCLE_PER_TRIGGER"),
        ({"time": "14:00"}, "D4S_TIME_NOT_MORNING"),
        ({"runs_dir": "data/sched/state/runs"}, "D4S_PROFILE_PATHS_OVERLAP"),
        ({"state_dir": "/tmp/d4s"}, "PRIVATE_DATA_PATH_REQUIRED"),
        ({"extra": 1}, "D4S_PROFILE_FIELDS"),
    ],
)
def test_profile_rejections(workspace, changes, code):
    with pytest.raises(ContractError, match=code):
        load_profile(profile(**changes))


def test_profile_accepts_only_the_authored_fixture_with_rights(workspace):
    other = profile()
    other["d4"]["sources"][0]["replay"] = "data/other.xml"
    with pytest.raises(ContractError, match="D4S_AUTHORED_FIXTURE_ONLY"):
        load_profile(other)
    no_rights = profile()
    no_rights["d4"]["rights"]["approved_sources"] = []
    with pytest.raises(ContractError, match="D4S_RIGHTS_NOT_APPROVED"):
        load_profile(no_rights)
    (workspace / AUTHORED_FIXTURE).write_bytes(b"<rss/>")
    with pytest.raises(ContractError, match="D4S_AUTHORED_FIXTURE_CHANGED"):
        load_profile(profile())


def test_live_collect_is_refused_before_any_state(workspace):
    with pytest.raises(ContractError, match="D4S_LIVE_COLLECT_FORBIDDEN"):
        fire("2026-11-18T08:01", profile(d4={"mode": "LIVE_COLLECT"}))
    assert not STATE.exists()


# -- execução, idempotência e recuperação -----------------------------------------


def test_scheduled_runs_reuse_state_and_never_repeat_a_completed_slot(workspace):
    first = fire("2026-11-18T08:01")
    assert first["event"] == "COMPLETED" and first["kind"] == "ON_TIME"
    assert first["counts"]["processed"] == first["counts"]["observed"] == 3
    assert first["next_slot"] == "2026-11-20T08:00-03:00"
    assert first["alert_authorized"] is False and first["notifications"] == 0
    again = fire("2026-11-18T09:30")
    assert again["event"] == "SKIPPED_SLOT_DONE"
    second = fire("2026-11-20T08:00")
    assert second["event"] == "COMPLETED"
    assert second["counts"]["processed"] == 0 and second["counts"]["duplicates"] == 3
    assert first["output"] != second["output"]
    for summary in (first, second):
        reopened = reopen(Path(summary["output"]), STATE)
        assert reopened["cycles"][0]["counts"] == summary["counts"]
    assert [e["event"] for e in journal()] == [
        "STARTED",
        "COMPLETED",
        "SKIPPED_SLOT_DONE",
        "STARTED",
        "COMPLETED",
    ]


def test_computer_off_recovers_only_the_latest_slot_and_marks_the_rest_missed(workspace):
    fire("2026-11-16T08:00")
    resumed = fire("2026-11-23T10:00")
    assert resumed["slot"] == "2026-11-23T08:00-03:00"
    assert resumed["kind"] == "RECOVERY" and resumed["lateness_seconds"] == 7200
    assert resumed["missed"] == ["2026-11-18T08:00-03:00", "2026-11-20T08:00-03:00"]
    assert [e["slot"] for e in events("MISSED")] == resumed["missed"]
    assert len(events("STARTED")) == 2
    # Os horários perdidos não são executados depois, nem registrados de novo.
    assert fire("2026-11-23T11:00")["event"] == "SKIPPED_SLOT_DONE"
    assert len(events("MISSED")) == 2


def test_boot_before_the_morning_slot_recovers_the_previous_one(workspace):
    fire("2026-11-16T08:00")
    early = fire("2026-11-23T07:00")
    assert early["slot"] == "2026-11-20T08:00-03:00" and early["kind"] == "RECOVERY"
    assert early["missed"] == ["2026-11-18T08:00-03:00"]
    on_time = fire("2026-11-23T08:00")
    assert on_time["slot"] == "2026-11-23T08:00-03:00" and on_time["kind"] == "ON_TIME"
    assert on_time["missed"] == []


def test_concurrent_execution_on_the_same_state_is_skipped(workspace):
    STATE.mkdir(parents=True)
    fd = acquire(STATE / "d4s.lock")
    assert fd is not None
    try:
        busy = fire("2026-11-18T08:01")
    finally:
        release(fd)
    assert busy["event"] == "SKIPPED_STATE_LOCKED"
    assert events("STARTED") == [] and not Path("data/sched/runs").exists()
    assert fire("2026-11-18T08:02")["event"] == "COMPLETED"


def test_d4_failure_is_recorded_and_the_slot_stays_open(workspace):
    def broken(*args, **kwargs):
        raise RuntimeError("document text must never reach the journal")

    failed = fire("2026-11-18T08:01", d4_run=broken)
    assert failed["event"] == "FAILED" and failed["code"] == "RuntimeError"
    assert "document text" not in Path(STATE / "schedule.sqlite3").read_bytes().decode("latin-1")
    retry = fire("2026-11-18T08:30")
    assert retry["event"] == "COMPLETED" and retry["counts"]["processed"] == 3


def test_contract_failure_keeps_its_code(workspace):
    def integrity(*args, **kwargs):
        raise ContractError("D4_RUN_INTEGRITY")

    assert fire("2026-11-18T08:01", d4_run=integrity)["code"] == "D4_RUN_INTEGRITY"


def test_interrupted_process_is_recorded_released_and_resumed(workspace):
    def stop(row):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        fire("2026-11-18T08:01", d4_options={"before_document": stop})
    interrupted = events("INTERRUPTED")
    assert len(interrupted) == 1
    assert (Path(interrupted[0]["output"]) / "interrupted.json").is_file()
    resumed = fire("2026-11-18T08:20")
    assert resumed["event"] == "COMPLETED"
    # Ao menos uma vez: os documentos já ingeridos voltam como pendentes.
    assert resumed["counts"]["pending_resumed"] == resumed["counts"]["processed"] == 3


def test_killed_process_is_marked_abandoned_and_rerun(workspace):
    STATE.mkdir(parents=True)
    ScheduleJournal(STATE / "schedule.sqlite3").append(
        slot="2026-11-18T08:00-03:00",
        event="STARTED",
        execution_id="killed",
        origin="SIMULATED",
        at="2026-11-18T08:00:05-03:00",
        profile_sha256="x",
    )
    resumed = fire("2026-11-18T08:40")
    assert resumed["abandoned"] == ["2026-11-18T08:00-03:00"]
    assert events("ABANDONED")[0]["execution_id"] == "killed"
    assert resumed["event"] == "COMPLETED"


def test_clock_regression_does_not_run(workspace):
    fire("2026-11-20T08:00")
    assert fire("2026-11-18T08:00")["event"] == "SKIPPED_CLOCK_REGRESSION"
    assert len(events("STARTED")) == 1


def test_output_directories_are_exclusive(workspace, monkeypatch):
    monkeypatch.setattr(runner, "uuid4", lambda: "fixed")

    def creates_then_fails(config, state, output, **kwargs):
        output.mkdir()
        raise RuntimeError

    fire("2026-11-18T08:01", d4_run=creates_then_fails)
    second = fire("2026-11-18T08:02")
    assert second["event"] == "FAILED"
    assert second["code"] == "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"


def test_journal_is_append_only_and_free_of_document_text(workspace):
    summary = fire("2026-11-18T08:01")
    db = sqlite3.connect(STATE / "schedule.sqlite3")
    for statement in ("UPDATE events SET event = 'COMPLETED'", "DELETE FROM events"):
        with pytest.raises(sqlite3.DatabaseError, match="D4S_JOURNAL_APPEND_ONLY"):
            db.execute(statement)
    db.close()
    text = (STATE / "schedule.sqlite3").read_bytes().decode("latin-1") + json.dumps(summary)
    assert "arbapenem" not in text and "wastewater" not in text
    assert status(profile(), clock=clock("2026-11-18T09:00"))["slots"] == {
        "2026-11-18T08:00-03:00": "COMPLETED"
    }


# -- origem do disparo -------------------------------------------------------------


def test_invocation_id_alone_is_not_proof_of_a_calendar_trigger(workspace):
    manual = fire("2026-11-18T08:01", origin="MANUAL", environ={"INVOCATION_ID": "abc"})
    assert manual["origin"] == "MANUAL" and manual["invocation_id"] == "abc"
    assert manual["calendar_trigger"] == "UNVERIFIED"
    with pytest.raises(ContractError, match="D4S_SYSTEMD_ORIGIN_WITHOUT_INVOCATION_ID"):
        fire("2026-11-20T08:00", origin="SYSTEMD_UNIT", environ={})
    unit = fire("2026-11-20T08:00", origin="SYSTEMD_UNIT", environ={"INVOCATION_ID": "def"})
    assert unit["origin"] == "SYSTEMD_UNIT" and unit["calendar_trigger"] == "UNVERIFIED"
    assert {e["origin"] for e in events("STARTED")} == {"MANUAL", "SYSTEMD_UNIT"}
    source = (ROOT / "extensions/d4_scheduling/runner.py").read_text()
    assert '"calendar_trigger": "UNVERIFIED"' in source and '"VERIFIED"' not in source


def test_sigterm_handler_turns_into_an_interruption():
    with pytest.raises(KeyboardInterrupt):
        cli._terminate(signal.SIGTERM, None)


# -- unidades systemd: só geradas --------------------------------------------------


def test_units_are_rendered_privately_and_never_installed(workspace, monkeypatch):
    def no_systemctl(*args, **kwargs):
        pytest.fail("render não pode chamar processos externos")

    monkeypatch.setattr(subprocess, "run", no_systemctl)
    path = workspace / "profile.json"
    path.write_text(json.dumps(profile(time="06:40")))
    written = render(
        load_profile(profile(time="06:40")), path, Path("data/units"), Path(sys.executable), ROOT
    )
    timer = Path(written["aries-d4s.timer"]).read_text()
    service = Path(written["aries-d4s.service"]).read_text()
    assert "OnCalendar=Mon,Wed,Fri *-*-* 06:40:00 America/Sao_Paulo" in timer
    assert "Persistent=true" in timer
    assert f"--profile {path} --origin systemd" in service
    assert "User=" not in service and "@" not in timer + service
    assert "RestrictAddressFamilies=AF_UNIX" in service
    assert not (workspace / "home/.config/systemd").exists()
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW"):
        render(load_profile(profile()), path, Path("data/units"), Path(sys.executable), ROOT)
    spaced = workspace / "a b.json"
    spaced.write_text("{}")
    with pytest.raises(ContractError, match="D4S_UNIT_PROFILE_PATH"):
        render(load_profile(profile()), spaced, Path("data/u2"), Path(sys.executable), ROOT)


def test_units_refuse_the_versioned_example_profile(workspace):
    example = ROOT / "extensions/d4_scheduling/profile.example.json"
    with pytest.raises(ContractError, match="D4S_UNIT_EXAMPLE_PROFILE"):
        render(load_profile(profile()), example, Path("data/u3"), Path(sys.executable), ROOT)
    assert not Path("data/u3").exists()
    templates = sorted((ROOT / "extensions/d4_scheduling/systemd").glob("*.in"))
    assert [t.name for t in templates] == ["aries-d4s.service.in", "aries-d4s.timer.in"]
    for template in templates:
        assert "@PROFILE@" in template.read_text() or "@ON_CALENDAR@" in template.read_text()


def test_cli_run_in_a_clean_process_loads_no_network_llm_or_gcp_module(workspace):
    path = workspace / "profile.json"
    path.write_text(json.dumps(profile()))
    code = (
        "import sys, json, socket\n"
        "attempts = []\n"
        "def guard(*args, **kwargs):\n"
        "    attempts.append(1)\n"
        "    raise OSError('network forbidden')\n"
        "socket.socket.connect = guard\n"
        "socket.create_connection = guard\n"
        "import subprocess\n"
        "subprocess.Popen.__init__ = guard\n"
        "from d4_scheduling.__main__ import main\n"
        f"rc = main(['run', '--profile', {str(path)!r}])\n"
        # httpx e o auxiliar strict_json de s37_gcp.transport chegam por importação
        # transitiva (s39_p.storage); o que importa é não haver conexão, processo externo
        # nem os módulos de controle GCP, LLM ou e-mail.
        "roots = {'s41_p', 's42_p', 's43_p', 's49', 's51_b_c1', 'google', 'openai',"
        " 'anthropic', 'smtplib'}\n"
        "print(json.dumps({'rc': rc, 'blocked_attempts': len(attempts), 'loaded': sorted(m for m"
        " in sys.modules if m.split('.')[0] in roots)}))\n"
    )
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(workspace / "home"),
        "PYTHONPATH": os.pathsep.join(
            str(p) for p in (ROOT / "src", ROOT / "extensions", ROOT / "experimental", ROOT)
        ),
        "LANGSMITH_TRACING": "false",
    }
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    lines = done.stdout.strip().splitlines()
    result = json.loads(lines[-1])
    assert result == {"rc": 0, "blocked_attempts": 0, "loaded": []}
    summary = json.loads("\n".join(lines[:-1]))
    assert summary["origin"] == "MANUAL" and summary["event"] == "COMPLETED"
