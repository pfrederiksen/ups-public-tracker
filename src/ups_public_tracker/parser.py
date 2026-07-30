from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .models import ScanEvent, TrackingResult

PROGRESS_STATUSES = {
    "manifestupload": "Label Created",
    "firstupspossession": "On the Way",
    "intransit": "On the Way",
    "outfordelivery": "Out for Delivery",
    "delivered": "Delivered",
    "exception": "Exception",
}

MONTHS = {
    "cms.stapp.jan": 1,
    "cms.stapp.feb": 2,
    "cms.stapp.mar": 3,
    "cms.stapp.apr": 4,
    "cms.stapp.may": 5,
    "cms.stapp.jun": 6,
    "cms.stapp.jul": 7,
    "cms.stapp.aug": 8,
    "cms.stapp.sep": 9,
    "cms.stapp.oct": 10,
    "cms.stapp.nov": 11,
    "cms.stapp.dec": 12,
}


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _first_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def _scheduled_date(detail: dict[str, Any], *, now: datetime | None = None) -> str:
    scheduled = _first_dict(detail.get("scheduledDeliveryDateDetail"))
    month = MONTHS.get(_text(scheduled.get("monthCMSKey")).lower())
    day = _text(scheduled.get("dayNum"))
    if not month or not day.isdigit():
        return ""
    current = now or datetime.now(timezone.utc)
    try:
        return current.replace(month=month, day=int(day)).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _location(node: dict[str, Any]) -> str:
    raw = node.get("location")
    if isinstance(raw, str):
        return _text(raw)
    location = raw if isinstance(raw, dict) else {}
    address = location.get("address") if isinstance(location.get("address"), dict) else location
    return _text(
        " ".join(
            str(address.get(key) or "")
            for key in ("city", "stateProvince", "postalCode", "country")
            if address.get(key)
        )
    )


def _collect_events(node: Any, output: list[ScanEvent]) -> None:
    if isinstance(node, list):
        for child in node:
            _collect_events(child, output)
        return
    if not isinstance(node, dict):
        return
    status = _text(
        node.get("activityScan") or node.get("description") or node.get("eventDescription")
    )
    date = _text(node.get("activityDate") or node.get("date") or node.get("gmtDate"))
    event_time = _text(node.get("activityTime") or node.get("time") or node.get("gmtTime"))
    if status and (date or event_time):
        output.append(
            ScanEvent(
                timestamp=_text(f"{date} {event_time}"),
                location=_location(node),
                status=status,
            )
        )
    for child in node.values():
        if isinstance(child, (dict, list)):
            _collect_events(child, output)


def parse_tracking_response(
    data: dict[str, Any],
    tracking_number: str,
    *,
    now: datetime | None = None,
) -> TrackingResult:
    """Normalize the public UPS ``trackDetails`` response."""
    candidates = [data]
    candidates.extend(
        child
        for key in ("data", "response", "result")
        if isinstance((child := data.get(key)), dict)
    )
    for candidate in candidates:
        details = candidate.get("trackDetails")
        if not isinstance(details, list) or not details or not isinstance(details[0], dict):
            continue
        detail = details[0]
        package_status = _first_dict(detail.get("packageStatus"))
        if not package_status:
            package_status = _first_dict(detail.get("currentStatus"))
        status = _text(
            package_status.get("activityScan")
            or package_status.get("description")
            or package_status.get("status")
        )
        if not status:
            progress = _text(detail.get("progressBarType"))
            status = PROGRESS_STATUSES.get(progress.lower(), progress)
        package_details = _first_dict(detail.get("packageDetails"))
        expected = _text(package_details.get("deliveryDate") or detail.get("deliveryDate"))
        if not expected:
            expected = _scheduled_date(detail, now=now)

        history: list[ScanEvent] = []
        _collect_events(detail, history)
        if not status and history:
            status = history[0].status
        location = next((event.location for event in history if event.location), "")
        return TrackingResult(
            tracking_number=tracking_number.upper(),
            status=status,
            location=location,
            expected_delivery=expected,
            history=history[:10],
        )
    raise ValueError("UPS response did not contain a usable trackDetails payload")
