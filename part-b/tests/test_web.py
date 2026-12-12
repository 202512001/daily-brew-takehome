import json
import os
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

import web_server
from tests.mock_provider import MockProvider


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = web_server.HTTPServer(("127.0.0.1", 0), web_server.make_handler(lambda guard: MockProvider()))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def request(self, method, path, payload=None):
        conn = HTTPConnection("127.0.0.1", self.port)
        body = json.dumps(payload).encode() if payload is not None else None
        conn.request(method, path, body, {"Content-Type": "application/json"} if body else {})
        response = conn.getresponse()
        raw = response.read()
        status = response.status
        conn.close()
        return status, raw

    def test_regular_question_returns_answer_and_retrieval(self):
        status, raw = self.request("POST", "/api/ask", {"question": "How do I make cold brew at home?"})
        data = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertIn("MOCK ONLY", data["answer"])
        self.assertTrue(data["retrieved"])
        self.assertTrue(all("id" in item for item in data["retrieved"]))

    def test_order_question_bypasses_provider(self):
        with patch.object(web_server, "create_provider", side_effect=AssertionError("provider called")):
            status, raw = self.request("POST", "/api/ask", {"question": "My order hasn't arrived. Can you check its status?"})
        data = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertTrue(data["bypassed"])
        self.assertEqual((data["input_tokens"], data["output_tokens"]), (0, 0))

    def test_question_validation(self):
        for question in ("", "x" * 501):
            status, _ = self.request("POST", "/api/ask", {"question": question})
            self.assertEqual(status, 400)

    def test_static_path_protection(self):
        for path in ("/web/../.env", "/.env"):
            status, raw = self.request("GET", path)
            self.assertIn(status, (403, 404))
            self.assertNotIn(os.environ.get("GROQ_API_KEY", "__missing__").encode(), raw)

    def test_server_binds_loopback_and_responses_do_not_expose_environment(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        secret = "web-test-secret-value"
        with patch.dict(os.environ, {"WEB_TEST_SECRET": secret}):
            status, raw = self.request("POST", "/api/ask", {"question": "My order hasn't arrived. Can you check its status?"})
        self.assertEqual(status, 200)
        self.assertNotIn(secret.encode(), raw)


if __name__ == "__main__":
    unittest.main()
