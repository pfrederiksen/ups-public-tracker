from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .client import UPSClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Track one UPS package anonymously")
    parser.add_argument("tracking_number")
    parser.add_argument("--headed", action="store_true", help="show the bootstrap browser")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()

    result = UPSClient(headless=not args.headed, timeout_seconds=args.timeout).track(
        args.tracking_number
    )
    print(json.dumps(asdict(result), indent=2))


if __name__ == "__main__":
    main()
