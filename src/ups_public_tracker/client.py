from __future__ import annotations

import re
import threading
import time
from typing import Any
from urllib.parse import quote

from curl_cffi import requests as curl_requests
from playwright.sync_api import sync_playwright

from .models import TrackingResult
from .parser import parse_tracking_response

TRACKING_RE = re.compile(r"^1Z[0-9A-Z]{16}$", re.IGNORECASE)
ENDPOINT = "https://webapis.ups.com/track/api/Track/GetStatus?loc=en_US"


class UPSTrackingError(RuntimeError):
    pass


class UPSClient:
    """Small client for UPS's anonymous public tracking web flow.

    The endpoint is undocumented. Keep request volume low and expect breakage.
    """

    def __init__(
        self,
        *,
        headless: bool = True,
        timeout_seconds: int = 20,
        minimum_interval_seconds: float = 120.0,
    ) -> None:
        self.headless = headless
        self.timeout_seconds = timeout_seconds
        self.minimum_interval_seconds = max(0.0, minimum_interval_seconds)
        self._last_request_at = 0.0
        self._lock = threading.Lock()

    def _pace(self) -> None:
        with self._lock:
            remaining = self.minimum_interval_seconds - (time.monotonic() - self._last_request_at)
            if remaining > 0:
                time.sleep(remaining)
            self._last_request_at = time.monotonic()

    def _bootstrap(self, tracking_number: str) -> tuple[list[dict[str, Any]], str]:
        page_url = f"https://www.ups.com/track?loc=en_US&tracknum={quote(tracking_number)}"
        timeout_ms = self.timeout_seconds * 1000
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=self.headless)
            context = browser.new_context(locale="en-US", timezone_id="America/Los_Angeles")
            page = context.new_page()
            try:
                page.goto(page_url, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(1500)
                cookies = context.cookies(["https://www.ups.com", "https://webapis.ups.com"])
            finally:
                browser.close()
        return cookies, page_url

    def track(self, tracking_number: str) -> TrackingResult:
        tracking = tracking_number.strip().upper()
        if not TRACKING_RE.fullmatch(tracking):
            raise ValueError("expected an 18-character UPS tracking number beginning with 1Z")

        self._pace()
        cookies, page_url = self._bootstrap(tracking)
        cookie_map = {
            str(row.get("name") or ""): str(row.get("value") or "")
            for row in cookies
            if isinstance(row, dict)
        }
        csrf_cookie = cookie_map.get("X-CSRF-TOKEN", "")
        xsrf_token = cookie_map.get("X-XSRF-TOKEN-ST", "")
        if not csrf_cookie or not xsrf_token:
            raise UPSTrackingError("UPS did not issue the expected anonymous CSRF state")

        response = curl_requests.post(
            ENDPOINT,
            headers={
                "accept": "application/json, text/plain, */*",
                "accept-language": "en-US,en;q=0.9",
                "content-type": "application/json",
                "origin": "https://www.ups.com",
                "referer": page_url,
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site",
                "x-xsrf-token": xsrf_token,
            },
            cookies={"X-CSRF-TOKEN": csrf_cookie},
            json={
                "Locale": "en_US",
                "TrackingNumber": [tracking.lower()],
                "isBarcodeScanned": False,
                "Requester": "st",
                "returnToValue": "",
            },
            impersonate="chrome",
            timeout=self.timeout_seconds,
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise UPSTrackingError(f"UPS returned HTTP {response.status_code}")
        try:
            payload = response.json()
        except Exception as exc:
            raise UPSTrackingError("UPS returned a non-JSON response") from exc
        if not isinstance(payload, dict):
            raise UPSTrackingError("UPS returned an unexpected response shape")
        try:
            return parse_tracking_response(payload, tracking)
        except ValueError as exc:
            raise UPSTrackingError(str(exc)) from exc
