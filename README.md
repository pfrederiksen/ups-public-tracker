![ups-public-tracker](docs/images/header.png)

# ups-public-tracker

Experimental Python client for retrieving UPS package status through the same
anonymous public web flow used by `ups.com`.

It does **not** require a UPS login, developer account, OAuth client, API key,
or shipper account.

> [!WARNING]
> This project uses an undocumented UPS web endpoint. It can change or stop
> working without notice. Use low request rates, cache results, and comply with
> UPS's terms and applicable law. This is not affiliated with or endorsed by
> UPS. For supported production integrations, use the official UPS Track API.

## Why this exists

UPS's supported Track API requires OAuth credentials. The public tracking page
can display basic package information anonymously, but a plain HTTP request is
often rejected because the flow depends on browser-issued CSRF state and a
browser-like TLS/HTTP fingerprint.

This package performs the narrow sequence needed for one lookup:

1. Open the public UPS tracking page in local Chromium.
2. Collect the anonymous CSRF cookie pair issued by UPS.
3. Replay the page's `GetStatus` request with `curl_cffi` using a Chrome
   fingerprint.
4. Normalize the response into status, location, expected delivery, and recent
   scan history.

No credentials, persistent browser profile, proxy service, CAPTCHA solver, or
antibot-token vendor is used.

## Status

Alpha. The transport has produced live UPS-owned tracking data, and the parser
is covered by sanitized fixtures. The endpoint remains undocumented and should
not be treated as an SLA-backed service.

## Installation

Python 3.10 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
playwright install chromium
```

On a minimal Linux server, Playwright may also need operating-system browser
dependencies:

```bash
playwright install --with-deps chromium
```

## CLI

```bash
ups-public-track 1Z999AA10123456784
```

The command prints JSON:

```json
{
  "tracking_number": "1Z999AA10123456784",
  "status": "On the Way",
  "location": "Hodgkins IL US",
  "expected_delivery": "2026-07-31",
  "history": [
    {
      "timestamp": "07/29/2026 4:12 P.M.",
      "location": "Hodgkins IL US",
      "status": "On the Way"
    }
  ]
}
```

Use `--headed` if UPS does not issue the expected anonymous state in headless
Chromium:

```bash
ups-public-track --headed 1Z999AA10123456784
```

## Python

```python
from ups_public_tracker import UPSClient

client = UPSClient(
    headless=True,
    timeout_seconds=20,
    minimum_interval_seconds=120,
)
result = client.track("1Z999AA10123456784")

print(result.status)
print(result.expected_delivery)
for event in result.history:
    print(event.timestamp, event.location, event.status)
```

`minimum_interval_seconds` defaults to 120 seconds between calls made by the
same client instance. That is intentionally conservative. Applications should
also cache results and coordinate limits across processes.

## Failure behavior

The client fails closed:

- invalid tracking numbers raise `ValueError`;
- missing CSRF state, HTTP blocks, non-JSON responses, and unknown response
  shapes raise `UPSTrackingError`;
- it never invents a status or returns an older cached result.

UPS may return a temporary denial even when the previous request succeeded.
Do not respond by retrying rapidly. Back off for hours, not seconds.

## Privacy

A tracking number is personal operational data. Avoid logging it unnecessarily.
Fixtures in this repository use synthetic numbers and sanitized payloads.
The library does not persist cookies, browser profiles, or responses.

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest -q
```

Live tests are intentionally absent from CI. Public CI should not repeatedly
probe a carrier endpoint, and a real tracking number should never be stored in
repository secrets merely to prove the transport still works.

## Scope and non-goals

This project is intentionally small:

- UPS package tracking only;
- one tracking number per request;
- no bulk scraper or proxy rotation;
- no CAPTCHA solving or commercial antibot bypass;
- no promise of compatibility with every country/locale;
- no official UPS API support.

## Prior art

The anonymous `GetStatus` flow has also appeared in community shipment tools,
including:

- [parcelcli](https://github.com/cavit99/parcelcli)
- [paqq](https://github.com/doprdele/paqq)

This implementation focuses on a reusable Python client, Chrome-compatible
transport, normalized output, conservative pacing, and fail-closed behavior.

## Contributing

Bug reports with sanitized response shapes are welcome. Never post a live
tracking number, cookie, full response containing personal information, or
account data in an issue.

If UPS changes the payload, add a redacted fixture and parser test with the fix.

## License

MIT. UPS and the UPS logo are trademarks of United Parcel Service of America,
Inc. This project is independent and unaffiliated.
