import threading
from enum import Enum
from typing import Any, Dict, List, Optional

from je_load_density.utils.test_record.run_statistics import RunStatistics

DEFAULT_BODY_CHARS = 10_000
_TRIM_SLACK = 1.1


class ResponseBodies(str, Enum):
    """Which records keep the response's text, content and headers."""

    NONE = "none"
    FAILURES = "failures"
    ALL = "all"


class TestRecord:
    """
    測試紀錄類別
    Test record class

    用來保存成功與失敗的測試紀錄。
    Used to store success and failure test records.

    The two lists may be read and changed directly. ``add`` is how the engines record: it also
    keeps the lists within ``max_records``, while :meth:`live_summary` still counts every request.
    """

    def __init__(self) -> None:
        # 成功測試紀錄 (Success test records)
        self.test_record_list: List[Dict] = []
        # 失敗測試紀錄 (Failure test records)
        self.error_record_list: List[Dict] = []
        self.response_bodies = ResponseBodies.FAILURES
        self.max_body_chars: Optional[int] = DEFAULT_BODY_CHARS
        self.max_records: Optional[int] = None
        self.dropped_records = 0
        self._lock = threading.Lock()
        self._statistics = RunStatistics()
        self._counted = [0, 0]
        self._last_counted: List[Optional[Dict]] = [None, None]

    def keeps_body(self, successful: bool) -> bool:
        """Tell an engine whether to put the response into the record it is about to add."""
        return self.response_bodies is ResponseBodies.ALL or (
            not successful and self.response_bodies is ResponseBodies.FAILURES)

    def clip_body(self, text: str) -> str:
        """Shorten a body to ``max_body_chars``."""
        return text if self.max_body_chars is None else text[:self.max_body_chars]

    def add(self, entry: Dict[str, Any], successful: bool) -> None:
        """Record one finished request and drop the oldest ones beyond ``max_records``."""
        records = self.test_record_list if successful else self.error_record_list
        records.append(entry)
        if self.max_records is not None and len(records) > self.max_records * _TRIM_SLACK:
            with self._lock:
                self._count_new()
                excess = len(records) - self.max_records
                del records[:excess]
                self._counted[0 if successful else 1] -= excess
                self.dropped_records += excess

    def live_summary(self) -> Dict[str, Any]:
        """Summarise every request since the last clear, dropped records included.

        Only records added since the previous call are read, so polling a long run stays cheap.
        Percentiles are within 1% of the exact ones.
        """
        with self._lock:
            self._count_new()
            return self._statistics.summary()

    def _count_new(self) -> None:
        lists = (self.test_record_list, self.error_record_list)
        if not all(self._continues(index, records) for index, records in enumerate(lists)):
            # Someone emptied or replaced a list directly: what it holds now is the run.
            self._restart_count()
        for index, records in enumerate(lists):
            end = len(records)
            for record in records[self._counted[index]:end]:
                self._statistics.add(record, successful=index == 0)
            self._counted[index] = end
            self._last_counted[index] = records[end - 1] if end else None

    def _continues(self, index: int, records: List[Dict]) -> bool:
        counted = self._counted[index]
        return counted == 0 or (len(records) >= counted and records[counted - 1] is self._last_counted[index])

    def _restart_count(self) -> None:
        self._statistics = RunStatistics()
        self._counted = [0, 0]
        self._last_counted = [None, None]
        self.dropped_records = 0

    def replace_records(self, successes: List[Dict], failures: List[Dict]) -> None:
        """Show another process's records in place of this one's."""
        with self._lock:
            self.test_record_list[:] = successes
            self.error_record_list[:] = failures
            self._restart_count()

    def clear_records(self) -> None:
        """
        清除所有測試紀錄
        Clear all test records
        """
        self.replace_records([], [])


# 建立全域測試紀錄實例
# Create global test record instance
test_record_instance = TestRecord()


def configure_records(response_bodies: str = ResponseBodies.FAILURES.value,
                      max_body_chars: Optional[int] = DEFAULT_BODY_CHARS,
                      max_records: Optional[int] = None) -> Dict[str, Any]:
    """Choose how much of each request the records keep, for this process's later requests.

    ``response_bodies`` is ``"none"``, ``"failures"`` or ``"all"``; a body longer than
    ``max_body_chars`` is cut, and ``None`` keeps it whole. ``max_records`` keeps only that many
    of the newest successes and as many failures: summaries still cover every request, reports
    that list requests cover the kept ones.
    """
    for name, value in (("max_body_chars", max_body_chars), ("max_records", max_records)):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
            raise ValueError(f"{name} must be a positive integer or null")
    test_record_instance.response_bodies = ResponseBodies(response_bodies)
    test_record_instance.max_body_chars = max_body_chars
    test_record_instance.max_records = max_records
    return {"response_bodies": response_bodies, "max_body_chars": max_body_chars, "max_records": max_records}
