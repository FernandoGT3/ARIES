"""Preferência sequencial exata; somente células/componentes, sem texto ou modelos."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Sequence

from aries.calibration_capacity.solver import solve
from aries.contracts import ContractError

ALGORITHM = "historical-ranking-exact-lookahead-v1"


@dataclass(frozen=True)
class Option:
    cell: int
    component: str


def remaining_options(rows: Sequence[Option], unavailable: set[str]) -> list[frozenset[int]]:
    groups: dict[str, set[int]] = defaultdict(set)
    for row in rows:
        if row.component not in unavailable:
            groups[row.component].add(row.cell)
    return [frozenset(cells) for cells in groups.values()]


def choose(
    rows: Sequence[Option], sources: tuple[int, ...], strata: tuple[int, ...]
) -> tuple[int, ...] | None:
    """Lexicographically first feasible tuple of positions in the supplied total order."""
    if solve(remaining_options(rows, set()), sources, strata).witness_counts is None:
        return None
    left_sources, left_strata = list(sources), list(strata)
    used: set[str] = set()
    selected = []
    for pos, row in enumerate(rows):
        source, stratum = divmod(row.cell, 4)
        if row.component in used or not left_sources[source] or not left_strata[stratum]:
            continue
        next_sources, next_strata = left_sources.copy(), left_strata.copy()
        next_sources[source] -= 1
        next_strata[stratum] -= 1
        residual = remaining_options(rows[pos + 1 :], used | {row.component})
        if solve(residual, tuple(next_sources), tuple(next_strata)).witness_counts is not None:
            selected.append(pos)
            used.add(row.component)
            left_sources, left_strata = next_sources, next_strata
    if any(left_sources) or any(left_strata):
        raise ContractError("selection: prefixo factível não concluído")
    return tuple(selected)


def verify_preference(
    rows: Sequence[Option],
    selected: tuple[int, ...],
    sources: tuple[int, ...],
    strata: tuple[int, ...],
) -> None:
    """Independent check of constraints and all earlier feasible exchanges.

    Does not call choose or reconstruct its accepted decisions. First establishes
    that the submitted set is a feasible completion; then disproves every omitted
    earlier candidate under the submitted prefix, using the exact S20 oracle.
    """
    if (
        any(type(i) is not int or not 0 <= i < len(rows) for i in selected)
        or tuple(sorted(set(selected))) != selected
        or len(selected) != sum(sources)
    ):
        raise ContractError("selection: posições inválidas")
    actual = [rows[i] for i in selected]
    if (
        len({r.component for r in actual}) != len(actual)
        or tuple(sum(r.cell // 4 == s for r in actual) for s in range(2)) != sources
        or tuple(sum(r.cell % 4 == s for r in actual) for s in range(4)) != strata
    ):
        raise ContractError("selection: margens/grupos inválidos")
    prefix: list[Option] = []
    membership = set(selected)
    for pos, row in enumerate(rows):
        if pos in membership:
            prefix.append(row)
            continue
        occupied = {r.component for r in prefix}
        left_source = [n - sum(r.cell // 4 == s for r in prefix) for s, n in enumerate(sources)]
        left_strata = [n - sum(r.cell % 4 == s for r in prefix) for s, n in enumerate(strata)]
        s, t = divmod(row.cell, 4)
        if row.component in occupied or left_source[s] == 0 or left_strata[t] == 0:
            continue
        left_source[s] -= 1
        left_strata[t] -= 1
        # Deliberately rebuild residual independently of remaining_options/choose.
        alternatives: dict[str, set[int]] = {}
        for later in rows[pos + 1 :]:
            if later.component not in occupied and later.component != row.component:
                alternatives.setdefault(later.component, set()).add(later.cell)
        proof = solve(
            [frozenset(v) for v in alternatives.values()], tuple(left_source), tuple(left_strata)
        )
        if proof.witness_counts is not None:
            raise ContractError("selection: alternativa anterior factível foi omitida")
