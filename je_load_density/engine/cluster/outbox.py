"""Records of a worker on their way to the master."""

from collections import deque

from je_load_density.engine.cluster.wire import Channel

_BATCH = 200
_UNCONFIRMED = 8
_LIMIT = 100_000


class Outbox:
    """Keep each batch until the master confirmed it, so that a new connection can send it again.

    Batches are numbered; the master skips one that it already has. At most ``limit`` records
    wait. Later ones are dropped and counted, because a slow master must not fill the memory.
    """

    def __init__(self, limit: int = _LIMIT) -> None:
        self._limit = limit
        self._waiting: deque[dict] = deque()
        self._sent: deque[tuple[int, list[dict]]] = deque()
        self._sequence = 0
        self.dropped = 0

    @property
    def unconfirmed(self) -> int:
        """Records that the master may not have."""
        return len(self._waiting) + sum(len(entries) for _sequence, entries in self._sent)

    def add(self, entry: dict) -> None:
        """Queue one record."""
        if len(self._waiting) >= self._limit:
            self.dropped += 1
        else:
            self._waiting.append(entry)

    def send(self, channel: Channel) -> None:
        """Send as many batches as the master may have unconfirmed at a time."""
        while self._waiting and len(self._sent) < _UNCONFIRMED:
            entries = [self._waiting.popleft() for _ in range(min(_BATCH, len(self._waiting)))]
            self._sequence += 1
            self._sent.append((self._sequence, entries))
            channel.send("records", sequence=self._sequence, entries=entries)

    def confirm(self, sequence: int) -> None:
        """Forget the batches up to ``sequence``."""
        while self._sent and self._sent[0][0] <= sequence:
            self._sent.popleft()

    def resume(self, channel: Channel, confirmed: int) -> None:
        """Send again what the previous connection did not get confirmed."""
        self.confirm(confirmed)
        for sequence, entries in self._sent:
            channel.send("records", sequence=sequence, entries=entries)
