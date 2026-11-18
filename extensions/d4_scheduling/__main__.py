"""CLI da D4-S. Nenhum comando instala, ativa ou remove unidades do systemd.

    python -m d4_scheduling run --profile PERFIL.json [--origin manual|systemd]
    python -m d4_scheduling status --profile PERFIL.json
    python -m d4_scheduling next --profile PERFIL.json [--count N]
    python -m d4_scheduling check-calendar --profile PERFIL.json [--count N]
    python -m d4_scheduling render-units --profile PERFIL.json --output data/DIR \\
        [--python CAMINHO] [--repo CAMINHO]

A saída traz só slots, estados, contagens e identidades; nunca texto documental.
Códigos de saída de ``run``: 0 concluído ou ignorado, 1 falha, 130 interrompido.
"""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
from datetime import timezone
from pathlib import Path
from types import FrameType
from typing import Any

from aries.contracts import ContractError

from .profile import load_profile
from .runner import invoke, status, utc_now
from .slots import slot_key
from .units import expected, render, systemd_calendar

ORIGIN = {"manual": "MANUAL", "systemd": "SYSTEMD_UNIT"}


def _terminate(signum: int, frame: FrameType | None) -> None:
    # SIGTERM (systemctl stop, TimeoutStartSec) vira interrupção registrada no diário.
    raise KeyboardInterrupt


def _profile(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ContractError("D4S_PROFILE_FIELDS")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="d4_scheduling")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "status", "next", "check-calendar", "render-units"):
        command = sub.add_parser(name)
        command.add_argument("--profile", type=Path, required=True)
        if name == "run":
            command.add_argument("--origin", choices=sorted(ORIGIN), default="manual")
        if name in ("next", "check-calendar"):
            command.add_argument("--count", type=int, default=6)
        if name == "render-units":
            command.add_argument("--output", type=Path, required=True)
            command.add_argument("--python", type=Path, default=Path(sys.executable))
            command.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    code = 0
    try:
        value = _profile(args.profile)
        if args.command == "run":
            previous = signal.signal(signal.SIGTERM, _terminate)
            try:
                result = invoke(value, origin=ORIGIN[args.origin])
            except KeyboardInterrupt:
                print(json.dumps({"event": "INTERRUPTED"}))
                return 130
            finally:
                signal.signal(signal.SIGTERM, previous)
            code = 1 if result["event"] == "FAILED" else 0
        elif args.command == "status":
            result = status(value)
        elif args.command in ("next", "check-calendar"):
            if not 1 <= args.count <= 52:
                raise ContractError("D4S_COUNT")
            calendar = load_profile(value).calendar
            now = utc_now()
            mine = expected(calendar, now, args.count)
            result = {
                "on_calendar": calendar.on_calendar(),
                "next": [slot_key(s.astimezone(calendar.zone)) for s in mine],
            }
            if args.command == "check-calendar":
                theirs = systemd_calendar(calendar, now, args.count)
                result["systemd_utc"] = [s.isoformat() for s in theirs]
                result["agree"] = theirs == [s.astimezone(timezone.utc) for s in mine]
                code = 0 if result["agree"] else 1
        else:
            profile = load_profile(value)
            result = {
                "units": render(
                    profile,
                    args.profile.resolve(),
                    args.output,
                    args.python.absolute(),
                    args.repo.resolve(),
                ),
                "on_calendar": profile.calendar.on_calendar(),
                "installed": False,
            }
    except (ContractError, OSError, json.JSONDecodeError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": type(error).__name__, "detail": str(error)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
