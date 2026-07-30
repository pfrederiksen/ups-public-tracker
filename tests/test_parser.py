import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ups_public_tracker.parser import parse_tracking_response

FIXTURE = Path(__file__).parent / "fixtures" / "get_status.json"


def test_parses_public_track_details() -> None:
    payload = json.loads(FIXTURE.read_text())
    result = parse_tracking_response(
        payload,
        "1Z999AA10123456784",
        now=datetime(2026, 7, 29, tzinfo=timezone.utc),
    )
    assert result.status == "On the Way"
    assert result.location == "Hodgkins IL US"
    assert result.expected_delivery == "2026-07-31"
    assert len(result.history) == 1


def test_rejects_missing_track_details() -> None:
    with pytest.raises(ValueError, match="trackDetails"):
        parse_tracking_response({}, "1Z999AA10123456784")
