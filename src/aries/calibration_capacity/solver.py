"""Prova exata sobre células possíveis por componente; nenhuma identidade ou texto."""

from collections import Counter
from dataclasses import dataclass
from typing import Sequence

from aries.contracts import ContractError

ALGORITHM = "calibration-margin-feasibility-v1"
ORDERING = "component-cell-mask-v1"


@dataclass(frozen=True)
class FeasibilityProof:
    witness_counts: tuple[int, ...] | None
    states_examined: int


def _complete(
    capacity: tuple[int, ...], sources: tuple[int, ...], strata: tuple[int, ...]
) -> tuple[int, ...] | None:
    """Necessary and sufficient integer intervals for independent cells in a 2×4 table."""
    if min((*sources, *strata)) < 0 or sum(sources) != sum(strata):
        return None
    lower = [max(0, strata[j] - capacity[j + 4]) for j in range(4)]
    upper = [min(strata[j], capacity[j]) for j in range(4)]
    if any(a > b for a, b in zip(lower, upper, strict=True)) or not (
        sum(lower) <= sources[0] <= sum(upper)
    ):
        return None
    remainder = sources[0] - sum(lower)
    for j in range(4):
        added = min(remainder, upper[j] - lower[j])
        lower[j] += added
        remainder -= added
    return tuple(lower + [strata[j] - lower[j] for j in range(4)])


def solve(
    components: Sequence[frozenset[int]],
    source_margins: tuple[int, ...],
    stratum_margins: tuple[int, ...],
) -> FeasibilityProof:
    """Exact existence, with ≤1 cell per component; cell index = source*4 + stratum.

    DFS visits every option (or omission) for multicell components; memoization is
    valid because future choices depend only on remaining components and margins.
    Singleton components reduce to independent integer capacities. Optimistic cell
    bounds may overcount multicell components, so they are used only for pruning.
    No resource cutoff yields INFEASIBLE; execution errors propagate to the caller.
    """
    if (
        len(source_margins) != 2
        or len(stratum_margins) != 4
        or any(type(n) is not int or n < 0 for n in (*source_margins, *stratum_margins))
        or sum(source_margins) != sum(stratum_margins)
        or any(
            not isinstance(c, frozenset)
            or not c
            or any(type(i) is not int or not 0 <= i < 8 for i in c)
            for c in components
        )
    ):
        raise ContractError("feasibility: margens/componentes inválidos")
    singles = Counter(next(iter(c)) for c in components if len(c) == 1)
    capacity = tuple(singles[i] for i in range(8))
    multiple = sorted(
        (c for c in components if len(c) > 1),
        key=lambda c: (len(c), sum(1 << i for i in c)),
    )
    suffix = [capacity] * (len(multiple) + 1)
    for pos in range(len(multiple) - 1, -1, -1):
        suffix[pos] = tuple(suffix[pos + 1][i] + (i in multiple[pos]) for i in range(8))
    # Iterative stack avoids a recursion depth limit masquerading as lack of capacity.
    stack: list[tuple[int, tuple[int, ...], tuple[int, ...], tuple[int, ...]]] = [
        (0, source_margins, stratum_margins, (0,) * 8)
    ]
    visited = set()
    while stack:
        pos, sources, strata, used = stack.pop()
        state = (pos, sources, strata)
        if state in visited:
            continue
        visited.add(state)
        if sum(strata) > sum(capacity) + len(multiple) - pos:
            continue
        if _complete(suffix[pos], sources, strata) is None:
            continue
        if pos == len(multiple) or sum(strata) == 0:
            remaining = _complete(capacity, sources, strata)
            if remaining is not None:
                return FeasibilityProof(
                    tuple(a + b for a, b in zip(used, remaining, strict=True)), len(visited)
                )
            continue
        stack.append((pos + 1, sources, strata, used))  # Omission visited last.
        for cell in sorted(multiple[pos], reverse=True):
            source, stratum = divmod(cell, 4)
            if sources[source] and strata[stratum]:
                next_sources, next_strata, next_used = list(sources), list(strata), list(used)
                next_sources[source] -= 1
                next_strata[stratum] -= 1
                next_used[cell] += 1
                stack.append((pos + 1, tuple(next_sources), tuple(next_strata), tuple(next_used)))
    return FeasibilityProof(None, len(visited))
