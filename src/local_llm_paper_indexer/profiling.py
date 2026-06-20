from __future__ import annotations

import csv
import json
import os
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterator


try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


@dataclass
class StageProfile:
    pdf_name: str
    stage: str
    wall_seconds: float
    process_cpu_seconds: float
    rss_mb_start: float | None
    rss_mb_end: float | None


class RunProfiler:
    def __init__(self, enabled: bool = False, run_info: dict[str, Any] | None = None) -> None:
        self.enabled = enabled
        self.run_info = run_info or {}
        self.records: list[StageProfile] = []

        if psutil is not None:
            self._process = psutil.Process(os.getpid())
        else:
            self._process = None

    def _rss_mb(self) -> float | None:
        if self._process is None:
            return None

        return self._process.memory_info().rss / (1024 * 1024)

    @contextmanager
    def stage(self, pdf_name: str, stage: str) -> Iterator[None]:
        if not self.enabled:
            yield
            return

        wall_start = time.perf_counter()
        cpu_start = time.process_time()
        rss_start = self._rss_mb()

        try:
            yield
        finally:
            wall_end = time.perf_counter()
            cpu_end = time.process_time()
            rss_end = self._rss_mb()

            self.records.append(
                StageProfile(
                    pdf_name=pdf_name,
                    stage=stage,
                    wall_seconds=wall_end - wall_start,
                    process_cpu_seconds=cpu_end - cpu_start,
                    rss_mb_start=rss_start,
                    rss_mb_end=rss_end,
                )
            )

    def write_csv(self, path: Path) -> None:
        if not self.enabled:
            return

        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "pdf_name",
                    "stage",
                    "wall_seconds",
                    "process_cpu_seconds",
                    "rss_mb_start",
                    "rss_mb_end",
                ],
            )
            writer.writeheader()

            for record in self.records:
                writer.writerow(asdict(record))

    def write_json(self, path: Path) -> None:
        if not self.enabled:
            return

        path.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "run_info": self.run_info,
            "records": [asdict(record) for record in self.records],
        }

        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
