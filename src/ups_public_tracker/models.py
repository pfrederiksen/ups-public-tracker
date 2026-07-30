from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ScanEvent:
    timestamp: str = ""
    location: str = ""
    status: str = ""


@dataclass(frozen=True)
class TrackingResult:
    tracking_number: str
    status: str = ""
    location: str = ""
    expected_delivery: str = ""
    history: list[ScanEvent] = field(default_factory=list)
