"""Modelos de unidades ``systemd --user`` da D4-S e conferência do calendário.

``render`` só grava os arquivos num diretório privado novo sob ``data/``; não copia nada
para ``~/.config/systemd/user``, não chama ``systemctl`` e não altera ``loginctl``.
``systemd_calendar`` executa apenas ``systemd-analyze calendar`` (leitura).
"""

from __future__ import annotations

import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from s39_p.storage import create

from aries.contracts import ContractError

from .profile import Profile
from .slots import Calendar

TEMPLATES = Path(__file__).parent / "systemd"
# O exemplo versionado nunca vira perfil de unidade: a instalação exige perfil dedicado.
EXAMPLE_PROFILE = Path(__file__).parent / "profile.example.json"
UNITS = ("aries-d4s.service", "aries-d4s.timer")
# Caracteres que exigiriam aspas, escapes ou especificadores do systemd.
_UNSAFE = re.compile(r"[\s\"'%$\\;`]")
_STAMP = r"\w{3} (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (\S+)"
_OCCURRENCE = re.compile(r"\s*(?:Next elapse|Iteration #(\d+)): " + _STAMP)
_IN_UTC = re.compile(r"\s*\(in UTC\): " + _STAMP)


def _absolute(path: Path, name: str) -> str:
    text = str(path)
    if not path.is_absolute() or _UNSAFE.search(text) or not path.exists():
        raise ContractError(f"D4S_UNIT_{name}_PATH")
    return text


def render(
    profile: Profile, profile_path: Path, output: Path, python: Path, repo: Path
) -> dict[str, str]:
    if profile_path.resolve() == EXAMPLE_PROFILE.resolve():
        raise ContractError("D4S_UNIT_EXAMPLE_PROFILE")
    values = {
        "@REPO@": _absolute(repo, "REPO"),
        "@PYTHON@": _absolute(python, "PYTHON"),
        "@PROFILE@": _absolute(profile_path, "PROFILE"),
        "@ON_CALENDAR@": profile.calendar.on_calendar(),
        "@TIMEZONE@": profile.calendar.timezone,
    }
    directory = create(output)
    written = {}
    for unit in UNITS:
        text = (TEMPLATES / f"{unit}.in").read_text(encoding="utf-8")
        for key, value in values.items():
            text = text.replace(key, value)
        if "@" in text:
            raise ContractError("D4S_UNIT_TEMPLATE_UNRESOLVED")
        target = directory / unit
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        written[unit] = str(target)
    return written


def systemd_calendar(calendar: Calendar, base: datetime, iterations: int) -> list[datetime]:
    """Próximos disparos segundo o próprio ``systemd-analyze calendar`` (UTC)."""
    stamp = base.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    completed = subprocess.run(
        [
            "systemd-analyze",
            "calendar",
            f"--iterations={iterations}",
            f"--base-time={stamp}",
            calendar.on_calendar(),
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
        env={"LC_ALL": "C", "PATH": os.environ.get("PATH", "/usr/bin:/bin")},
    )
    return parse_calendar_output(completed.stdout, iterations)


def _utc(stamp: str, zone: str) -> datetime:
    if zone != "UTC":
        raise ContractError("D4S_SYSTEMD_OUTPUT_NOT_UTC")
    return datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def parse_calendar_output(text: str, iterations: int) -> list[datetime]:
    """Disparos em UTC, na ordem, um por ocorrência, nos dois formatos do ``systemd-analyze``.

    Fuso local diferente de UTC: cada ``Next elapse``/``Iteration #n`` local vem seguido de
    ``(in UTC)``, e só esta representação conta (o mesmo disparo não é duplicado). Fuso local
    UTC: a própria linha da ocorrência já está em UTC e não há ``(in UTC)``. Saída sem as
    ``iterations`` ocorrências esperadas, fora de ordem ou sem UTC é recusada, nunca lida como
    calendário vazio.
    """
    found: list[datetime] = []
    pending: tuple[str, str] | None = None  # ocorrência local ainda sem a linha UTC
    for line in text.splitlines():
        occurrence = _OCCURRENCE.fullmatch(line)
        in_utc = _IN_UTC.fullmatch(line)
        if occurrence is not None:
            if pending is not None:
                found.append(_utc(*pending))
            number = int(occurrence.group(1) or 1)
            if number != len(found) + 1:
                raise ContractError("D4S_SYSTEMD_OUTPUT_ORDER")
            pending = (occurrence.group(2), occurrence.group(3))
        elif in_utc is not None:
            if pending is None:
                raise ContractError("D4S_SYSTEMD_OUTPUT_ORDER")
            found.append(_utc(in_utc.group(1), in_utc.group(2)))
            pending = None
    if pending is not None:
        found.append(_utc(*pending))
    if len(found) != iterations:
        raise ContractError("D4S_SYSTEMD_OUTPUT_INCOMPLETE")
    return found


def expected(calendar: Calendar, base: datetime, iterations: int) -> list[datetime]:
    found, current = [], base
    for _ in range(iterations):
        current = calendar.next(current)
        found.append(current.astimezone(timezone.utc))
    return found
