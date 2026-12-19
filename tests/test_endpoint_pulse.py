import contextlib
import io
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import endpoint_pulse


class MockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(0.2)
        status = 503 if self.path == "/unavailable" else 200
        body = b"ok"
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Expected when the client deliberately tests a short timeout.
            pass

    def log_message(self, format, *args):
        pass


class EndpointPulseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_success_includes_status_and_latency(self):
        result = endpoint_pulse.check_endpoint(self.base_url + "/ok", timeout=1)
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], 200)
        self.assertIsInstance(result["latency_ms"], float)
        self.assertIsNone(result["error"])

    def test_http_error_preserves_status(self):
        result = endpoint_pulse.check_endpoint(self.base_url + "/unavailable", timeout=1)
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 503)
        self.assertIn("HTTP 503", result["error"])
        self.assertIsNotNone(result["latency_ms"])

    def test_timeout_is_reported_as_failure(self):
        result = endpoint_pulse.check_endpoint(self.base_url + "/slow", timeout=0.03)
        self.assertFalse(result["ok"])
        self.assertIsNone(result["status"])
        self.assertIsNotNone(result["latency_ms"])
        self.assertTrue(result["error"])

    def test_invalid_url_is_reported_without_network_call(self):
        with patch.object(endpoint_pulse, "urlopen") as mocked:
            result = endpoint_pulse.check_endpoint("ftp://example.com/file")
        mocked.assert_not_called()
        self.assertFalse(result["ok"])
        self.assertIn("scheme", result["error"])
        self.assertIsNone(result["latency_ms"])

    def test_cli_json_and_nonzero_exit_when_any_endpoint_fails(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = endpoint_pulse.main([
                "--json", "--timeout", "1",
                self.base_url + "/ok", self.base_url + "/unavailable",
            ])
        self.assertEqual(code, 1)
        data = json.loads(output.getvalue())
        self.assertEqual([item["status"] for item in data], [200, 503])

    def test_cli_returns_zero_when_all_endpoints_pass(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = endpoint_pulse.main([self.base_url + "/ok"])
        self.assertEqual(code, 0)
        self.assertIn("1/1 endpoint(s) available", output.getvalue())

    def test_invalid_timeout_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            endpoint_pulse.main(["--timeout", "0", self.base_url + "/ok"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
