"""Decide how many users of each kind every worker runs."""

from collections.abc import Collection, Sequence


class Assignment:
    """Spread users evenly over the workers and by weight over the kinds, moving as few as possible."""

    def __init__(self, weights: Sequence[int]) -> None:
        self._weights = weights
        self.counts: dict[str, list[int]] = {}

    @property
    def total(self) -> int:
        """All users that are assigned to a worker."""
        return sum(map(sum, self.counts.values()))

    def set_workers(self, workers: Collection[str]) -> None:
        """Forget the users of workers that left, and give new ones an empty share."""
        self.counts = {worker: self.counts.get(worker) or [0] * len(self._weights) for worker in workers}

    def resize(self, users: int) -> None:
        """Assign ``users`` in total."""
        if not self.counts:
            return
        kinds = [sum(column) for column in zip(*self.counts.values(), strict=True)]
        loads = {worker: sum(counts) for worker, counts in self.counts.items()}
        for _ in range(users - sum(kinds)):
            kind = min(range(len(kinds)), key=lambda index: (kinds[index] + 1) / self._weights[index])
            self._change(self._least_loaded(loads, kind), kind, 1, kinds, loads)
        for _ in range(sum(kinds) - users):
            kind = max(range(len(kinds)), key=lambda index: kinds[index] / self._weights[index])
            worker = max((name for name in loads if self.counts[name][kind]), key=loads.__getitem__)
            self._change(worker, kind, -1, kinds, loads)
        self._balance(kinds, loads)

    def _least_loaded(self, loads: dict[str, int], kind: int) -> str:
        return min(loads, key=lambda name: (loads[name], self.counts[name][kind]))

    def _change(self, worker: str, kind: int, by: int, kinds: list[int], loads: dict[str, int]) -> None:
        self.counts[worker][kind] += by
        kinds[kind] += by
        loads[worker] += by

    def _balance(self, kinds: list[int], loads: dict[str, int]) -> None:
        while True:
            busy, idle = max(loads, key=loads.__getitem__), min(loads, key=loads.__getitem__)
            if loads[busy] - loads[idle] <= 1:
                return
            surplus = [more - less for more, less in zip(self.counts[busy], self.counts[idle], strict=True)]
            kind = surplus.index(max(surplus))
            self._change(busy, kind, -1, kinds, loads)
            self._change(idle, kind, 1, kinds, loads)
