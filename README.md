# endpoint-pulse

A small, dependency-free Python CLI for checking one or more HTTP(S) endpoints. It reports availability, HTTP status and elapsed response time; supports per-request timeouts and JSON output; and exits nonzero if any check fails.

## Requirements

- Python 3.10 or newer
- No third-party packages

## Usage

```console
python3 endpoint_pulse.py https://example.com https://api.example.com/health
```

Set the timeout for each endpoint (default: 5 seconds):

```console
python3 endpoint_pulse.py --timeout 2.5 https://example.com/health
```

Get machine-readable output suitable for scripts:

```console
python3 endpoint_pulse.py --json https://example.com/health
```

The command exits with status `0` only when every endpoint check succeeds, `1` when one or more checks fail, and `2` for invalid command-line arguments. HTTP status codes from 200 through 399 count as available. Redirects are followed by Python's standard HTTP client; the reported status is the final response. Network, TLS, DNS and timeout errors are included in the result as an error message. A URL must use `http` or `https`, include a hostname and contain no embedded credentials.

### JSON format

JSON mode prints an array, one object per input URL. Each object has `url`, `ok` (boolean), `status` (integer or `null`), `latency_ms` (number or `null`) and `error` (string or `null`). Latency measures the request through receipt of response headers. The client does not download response bodies.

Example:

```json
[
  {
    "url": "https://example.com/health",
    "ok": true,
    "status": 200,
    "latency_ms": 84.21,
    "error": null
  }
]
```

## Run tests

The tests use only `unittest` and a local mock HTTP server; they make no external network requests.

```console
python3 -m unittest discover -s tests -v
```

## Scope and safety

This tool makes a single GET request per URL, follows normal HTTP redirects, and does not retry, crawl, or inspect response content. Use it only for endpoints you are authorized to check.
