import json
import ssl
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.http import JsonHttpClient, build_ssl_context


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class HttpClientTests(unittest.TestCase):
    def test_build_ssl_context_returns_context(self) -> None:
        context = build_ssl_context()
        self.assertIsInstance(context, ssl.SSLContext)

    def test_get_json_passes_ssl_context_to_urlopen(self) -> None:
        client = JsonHttpClient()

        with patch("ref_audit.http.urlopen", return_value=FakeResponse({"ok": True})) as mocked_urlopen:
            payload = client.get_json("https://example.org/api")

        self.assertEqual(payload, {"ok": True})
        _, kwargs = mocked_urlopen.call_args
        self.assertIs(kwargs["context"], client.ssl_context)


if __name__ == "__main__":
    unittest.main()
