"""Local browser interface for Brew Buddy."""

import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote, urlsplit

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB_ROOT = os.path.join(ROOT, "web")
sys.path.insert(0, ROOT)

import baseline
from src.assistant import answer
from src.kb import load_entries
from src.metrics import cost_per_thousand, load_pricing
from src.providers import BudgetGuard, ProviderError, create_provider, estimate_tokens
from src.retrieval import default_retriever
from src.routing import should_bypass_order
from src.settings import integer


def make_handler(provider_factory=None):
    provider_factory = provider_factory or create_provider

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = unquote(urlsplit(self.path).path)
            if path == "/":
                target = os.path.join(WEB_ROOT, "index.html")
            elif path.startswith("/web/"):
                relative = path[len("/web/"):]
                if ".." in relative or os.path.isabs(relative) or "\\" in relative:
                    self.send_error(403)
                    return
                target = os.path.realpath(os.path.join(WEB_ROOT, relative))
                if os.path.commonpath([WEB_ROOT, target]) != os.path.realpath(WEB_ROOT):
                    self.send_error(403)
                    return
            else:
                self.send_error(404)
                return
            if not os.path.isfile(target):
                self.send_error(404)
                return
            with open(target, "rb") as source:
                data = source.read()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if urlsplit(self.path).path != "/api/ask":
                self.send_json(404, {"error": "Not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length <= 0 or length > 4096:
                self.send_json(400, {"error": "Request body must be at most 4 KB"})
                return
            try:
                payload = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self.send_json(400, {"error": "Invalid JSON"})
                return
            question = payload.get("question") if isinstance(payload, dict) else None
            if not isinstance(question, str) or not question.strip():
                self.send_json(400, {"error": "Question must be a non-empty string"})
                return
            if len(question) > 500:
                self.send_json(400, {"error": "Question must be 500 characters or fewer"})
                return

            retriever = default_retriever()
            bypass = should_bypass_order(question)
            try:
                provider = None if bypass else provider_factory(BudgetGuard(integer("MAX_CALLS", 100), False))
                pricing = load_pricing()
                result = answer(question, provider=provider, mode="mine", retriever=retriever)
                entries = retriever.retrieve(question, k=3)
                if result["bypassed"]:
                    mine_cost = baseline_cost = 0
                elif result["model"] == pricing["model"]:
                    mine_cost = cost_per_thousand(result["input_tokens"], result["output_tokens"], pricing) / 1000
                    baseline_input = estimate_tokens(baseline.SYSTEM_PROMPT.format(kb=baseline.load_kb()) + question)
                    baseline_cost = cost_per_thousand(baseline_input, result["output_tokens"], pricing) / 1000
                else:
                    mine_cost = baseline_cost = None
                response = {key: result[key] for key in ("answer", "bypassed", "input_tokens", "output_tokens", "usage_source", "model", "latency_s") if key in result}
                response["retrieved"] = entries and [{key: item[key] for key in ("id", "topic", "text")} for item in entries] or []
                response["cost"] = {"mine_rs": mine_cost, "baseline_rs": baseline_cost, "pricing_model": pricing["model"]}
                self.send_json(200, response)
            except (ProviderError, ValueError, OSError, KeyError) as exc:
                message = str(exc).lower()
                if "max_calls" in message or "rate limit" in message:
                    self.send_json(503, {"error": "Rate limit reached, try again"})
                elif "key" in message or "provider" in message or "model" in message:
                    self.send_json(503, {"error": "Set GROQ_API_KEY in part-b/.env"})
                else:
                    self.send_json(502, {"error": "Brew Buddy could not answer right now. Please try again."})

        def log_message(self, fmt, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    server = HTTPServer(("127.0.0.1", args.port), make_handler())
    print(f"Brew Buddy web demo: http://localhost:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
