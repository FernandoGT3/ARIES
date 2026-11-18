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
_UTC_LINE = re.compile(r"\(in UTC\): \w{3} (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC")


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
    return [
        datetime.strptime(match, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        for match in _UTC_LINE.findall(completed.stdout)
    ]


def expected(calendar: Calendar, base: datetime, iterations: int) -> list[datetime]:
    found, current = [], base
    for _ in range(iterations):
        current = calendar.next(current)
        found.append(current.astimezone(timezone.utc))
    return found
