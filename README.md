![ups-public-tracker](docs/images/header.png)

# ups-public-tracker

[![CI](https://github.com/pfrederiksen/ups-public-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/pfrederiksen/ups-public-tracker/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

Experimental Python client for retrieving UPS package status through the same
anonymous public web flow used by `ups.com`. It bootstraps CSRF state in local
Chromium, then replays the page's `GetStatus` request with a Chrome-compatible
TLS fingerprint so you can look up a single `1Z…` tracking number without a UPS
login, developer account, OAuth client, API key, or shipper account.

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

Alpha (`0.1.0`). The transport has produced live UPS-owned tracking data, and
the parser is covered by sanitized fixtures. The endpoint remains undocumented
and should not be treated as an SLA-backed service. CI runs on Python 3.10,
3.11, and 3.12.

## Installation

Python 3.10 or newer is required. After installing the package, install the
Playwright Chromium browser once on the machine that will run lookups.

### From a local clone (pip)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
playwright install chromium
```

### From Git (pip)

```bash
pip install "git+https://github.com/pfrederiksen/ups-public-tracker.git"
playwright install chromium
```

### Isolated CLI tools (pipx)

```bash
pipx install git+https://github.com/pfrederiksen/ups-public-tracker.git
pipx runpip ups-public-tracker playwright install chromium
```

### uv

```bash
uv pip install -e .
playwright install chromium
```

On a minimal Linux server, Playwright may also need operating-system browser
dependencies:

```bash
playwright install --with-deps chromium
```

## Quick start

### CLI

```bash
ups-public-track 1Z999AA10123456784
```

The command prints indented JSON on success:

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

Raise the browser and HTTP timeout (seconds; default `20`):

```bash
ups-public-track --timeout 40 1Z999AA10123456784
```

Show built-in help:

```bash
ups-public-track --help
```

### Python

```python
from ups_public_tracker import UPSClient, UPSTrackingError

client = UPSClient(
    headless=True,
    timeout_seconds=20,
    minimum_interval_seconds=120,
)
try:
    result = client.track("1Z999AA10123456784")
except ValueError:
    # Invalid tracking-number shape
    raise
except UPSTrackingError:
    # Missing CSRF state, HTTP failure, or unusable payload
    raise

print(result.status)
print(result.expected_delivery)
for event in result.history:
    print(event.timestamp, event.location, event.status)
```

Public exports: `UPSClient`, `UPSTrackingError`, `TrackingResult`, and
`ScanEvent`.

## Configuration

There are no environment variables or config files. Behavior is controlled by
CLI flags and `UPSClient` constructor arguments.

| Setting | CLI | Python | Default | Notes |
| --- | --- | --- | --- | --- |
| Tracking number | positional `tracking_number` | `track(tracking_number)` | required | Must match `1Z` + 16 alphanumeric characters (18 total), case-insensitive |
| Headed browser | `--headed` | `headless=False` | headless (`True`) | Shows the Playwright Chromium window used for CSRF bootstrap |
| Timeout | `--timeout SECONDS` | `timeout_seconds=…` | `20` | Applies to page load and the `GetStatus` HTTP call |
| Minimum interval | _(CLI uses default)_ | `minimum_interval_seconds=…` | `120` | Seconds between `track()` calls on the same client instance; set `0` to disable |

`minimum_interval_seconds` is intentionally conservative. Applications should
also cache results and coordinate limits across processes. The CLI constructs a
fresh `UPSClient` per invocation and therefore uses the 120-second default only
if you reuse a client in Python.

Locale is fixed to `en_US` for the tracking page and API request.

## Output and exit codes

### Result shape

| Field | Type | Meaning |
| --- | --- | --- |
| `tracking_number` | `str` | Normalized uppercase tracking number |
| `status` | `str` | Current package status text when available |
| `location` | `str` | First non-empty location from scan history |
| `expected_delivery` | `str` | Delivery date string when present, or a scheduled `YYYY-MM-DD` derived from the payload |
| `history` | `list[ScanEvent]` | Up to 10 scan events (`timestamp`, `location`, `status`) |

### CLI exit codes

| Code | When |
| --- | --- |
| `0` | Lookup succeeded; JSON written to stdout |
| non-zero | Invalid arguments, invalid tracking number (`ValueError`), transport/parser failure (`UPSTrackingError`), or other uncaught error |

The CLI does not swallow exceptions: failures surface as a traceback and a
non-zero process exit status.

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
Fixtures in this repository use synthetic numbers and sanitized payloads
(`tests/fixtures/get_status.json`). The library does not persist cookies,
browser profiles, or responses.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
ruff check .
pytest -q
```

Dev extras install `pytest` and `ruff` (see `pyproject.toml`). CI
(`.github/workflows/ci.yml`) runs the same `ruff check .` and `pytest -q`
commands on Python 3.10–3.12 for every push and pull request.

Live tests are intentionally absent from CI. Public CI should not repeatedly
probe a carrier endpoint, and a real tracking number should never be stored in
repository secrets merely to prove the transport still works.

There is no automated release or publish workflow in this repository. Version
`0.1.0` is declared in `pyproject.toml`.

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

MIT License. Copyright (c) 2026 Paul Frederiksen. See [LICENSE](LICENSE).

UPS and the UPS logo are trademarks of United Parcel Service of America, Inc.
This project is independent and unaffiliated.
