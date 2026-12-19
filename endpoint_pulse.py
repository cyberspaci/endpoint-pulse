#!/usr/bin/env python3
"""Check HTTP(S) endpoints using only the Python standard library."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

USER_AGENT = "endpoint-pulse/1.0"


def validate_url(url: str) -> str | None:
    """Return a useful validation error, or None when URL is usable."""
    try:
        parts = urlsplit(url)
        # Accessing .port also catches malformed/out-of-range port values.
        _ = parts.port
    except ValueError as exc:
        return f"invalid URL: {exc}"
    if parts.scheme.lower() not in ("http", "https"):
        return "URL scheme must be http or https"
    if not parts.hostname:
        return "URL must include a hostname"
    if parts.username is not None or parts.password is not None:
        return "URLs containing credentials are not supported"
    return None


def check_endpoint(url: str, timeout: float = 5.0) -> dict[str, Any]:
    """Check one URL and return a JSON-serializable result."""
    result: dict[str, Any] = {
        "url": url,
        "ok": False,
        "status": None,
        "latency_ms": None,
        "error": None,
    }
    validation_error = validate_url(url)
    if validation_error:
        result["error"] = validation_error
        return result

    request = Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    started = time.monotonic()
    try:
        with urlopen(request, timeout=timeout) as response:
            result["status"] = response.status
            result["ok"] = 200 <= response.status < 400
    except HTTPError as exc:
        # HTTPError is also a response: preserve its status for diagnostics.
        result["status"] = exc.code
        result["ok"] = 200 <= exc.code < 400
        if not result["ok"]:
            result["error"] = f"HTTP {exc.code} {exc.reason}"
        exc.close()
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        result["error"] = str(reason) or exc.__class__.__name__
    finally:
        result["latency_ms"] = round((time.monotonic() - started) * 1000, 2)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check HTTP(S) endpoint status and response latency."
    )
    parser.add_argument("urls", nargs="+", metavar="URL", help="endpoint(s) to check")
    parser.add_argument(
        "-t", "--timeout", type=float, default=5.0, metavar="SECONDS",
        help="per-endpoint timeout in seconds (default: 5)",
    )
    parser.add_argument(
        "--json", action="store_true", help="print machine-readable JSON"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a finite number greater than zero")

    results = [check_endpoint(url, args.timeout) for url in args.urls]
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for result in results:
            state = "UP" if result["ok"] else "DOWN"
            status = f"HTTP {result['status']}" if result["status"] is not None else "no response"
            latency = f"{result['latency_ms']:.2f} ms" if result["latency_ms"] is not None else "n/a"
            line = f"{state:<4} {result['url']} — {status}, {latency}"
            if result["error"]:
                line += f" ({result['error']})"
            print(line)
        passed = sum(1 for result in results if result["ok"])
        print(f"\n{passed}/{len(results)} endpoint(s) available")

    return 0 if all(result["ok"] for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
