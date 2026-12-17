# Copied from media-qc (github.com/Choky59/media-qc), src/media_qc/model.py.
"""Result types shared by every check, the reports and the DaVinci Resolve plugin."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

PASS, FAIL, WARN, SKIP = "pass", "fail", "warn", "skip"


@dataclass
class Issue:
    """A problem at a place in the file, in seconds from its start (so it can become a timeline marker)."""

    start: float
    end: float
    note: str


@dataclass
class CheckResult:
    check: str
    status: str
    message: str
    measured: dict = field(default_factory=dict)
    expected: dict = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return self.status == FAIL


@dataclass
class Report:
    file: str
    spec: str
    results: list[CheckResult]

    @property
    def passed(self) -> bool:
        return not any(r.failed for r in self.results)

    def to_dict(self) -> dict:
        return {"file": self.file, "spec": self.spec, "passed": self.passed,
                "results": [asdict(r) for r in self.results]}
