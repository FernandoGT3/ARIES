"""Calendário (slots) da D4-S: segunda, quarta e sexta, horário da manhã, fuso IANA.

Os horários previstos (slots) são instantes conscientes de fuso calculados com
``zoneinfo``; a identidade de um slot é a data e hora locais com o deslocamento UTC.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aries.contracts import ContractError

# Segunda, quarta e sexta (``date.weekday()``), na ordem do calendário systemd.
WEEKDAYS = (0, 2, 4)
SYSTEMD_DAYS = "Mon,Wed,Fri"
MORNING = (time(5, 0), time(11, 59))
_TIME = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
# Busca para trás limitada: o maior intervalo entre slots é de três dias.
_LOOKBACK_DAYS = 8


@dataclass(frozen=True)
class Calendar:
    timezone: str
    at: time

    @classmethod
    def parse(cls, timezone: str, value: str) -> Calendar:
        if not isinstance(value, str) or not _TIME.fullmatch(value):
            raise ContractError("D4S_TIME_FORMAT")
        hour, minute = (int(part) for part in value.split(":"))
        at = time(hour, minute)
        if not MORNING[0] <= at <= MORNING[1]:
            raise ContractError("D4S_TIME_NOT_MORNING")
        if not isinstance(timezone, str) or not timezone:
            raise ContractError("D4S_TIMEZONE")
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ContractError("D4S_TIMEZONE") from error
        return cls(timezone, at)

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def on_calendar(self) -> str:
        """Expressão ``OnCalendar`` equivalente, com o fuso na própria expressão."""
        return f"{SYSTEMD_DAYS} *-*-* {self.at:%H:%M}:00 {self.timezone}"

    def slot_on(self, day: date) -> datetime | None:
        if day.weekday() not in WEEKDAYS:
            return None
        return datetime.combine(day, self.at, tzinfo=self.zone)

    def _days(self, start: date, step: int) -> Iterator[date]:
        current = start
        while True:
            yield current
            current += timedelta(days=step)

    def latest(self, now: datetime) -> datetime:
        """Slot previsto mais recente com instante ``<= now``."""
        _aware(now)
        local = now.astimezone(self.zone)
        for offset in range(_LOOKBACK_DAYS):
            slot = self.slot_on(local.date() - timedelta(days=offset))
            if slot is not None and slot <= now:
                return slot
        raise ContractError("D4S_NO_SLOT")  # inalcançável com três dias por semana

    def next(self, now: datetime) -> datetime:
        """Primeiro slot previsto com instante ``> now``."""
        _aware(now)
        local = now.astimezone(self.zone)
        for offset in range(_LOOKBACK_DAYS):
            slot = self.slot_on(local.date() + timedelta(days=offset))
            if slot is not None and slot > now:
                return slot
        raise ContractError("D4S_NO_SLOT")

    def between(self, after: datetime, before: datetime) -> list[datetime]:
        """Slots com ``after < slot < before``, em ordem."""
        _aware(after)
        _aware(before)
        found = []
        slot = self.next(after)
        while slot < before:
            found.append(slot)
            slot = self.next(slot)
        return found


def slot_key(slot: datetime) -> str:
    """Identidade textual do slot: data e hora locais com deslocamento UTC."""
    return slot.isoformat(timespec="minutes")


def parse_slot(value: str) -> datetime:
    slot = datetime.fromisoformat(value)
    _aware(slot)
    return slot


def _aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractError("D4S_NAIVE_DATETIME")
