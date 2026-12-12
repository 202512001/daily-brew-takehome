"""Small REST-only adapters. Secrets are read from environment and never echoed."""

import json
import math
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.settings import integer, model_name, setting


TEMPERATURE = 0
TIMEOUT_SECONDS = 40
MAX_RETRIES = 3


def output_token_limit():
    return integer("MAX_OUTPUT_TOKENS", 400)


class ProviderError(RuntimeError):
    pass


class BudgetGuard:
    def __init__(self, max_calls, allow_over=False):
        self.max_calls = max_calls
        self.allow_over = allow_over
        self.calls = 0

    def consume(self):
        if self.calls >= self.max_calls and not self.allow_over:
            raise ProviderError(f"MAX_CALLS={self.max_calls} reached; rerun with --yes to continue")
        self.calls += 1


class RequestThrottle:
    def __init__(self, requests_per_minute):
        self.interval = 60 / max(1, requests_per_minute)
        self.last_request = None

    def wait(self):
        if self.last_request is not None:
            remaining = self.interval - (time.monotonic() - self.last_request)
            if remaining > 0:
                time.sleep(remaining)
        self.last_request = time.monotonic()


def estimate_tokens(text):
    """Fallback only: a transparent rough estimate for providers omitting usage."""
    return max(1, math.ceil(len(text) / 4))


def retry_delay(headers, retry_index):
    retry_after = headers.get("Retry-After") if headers else None
    if retry_after:
        try:
            return max(0, min(60, float(retry_after)))
        except ValueError:
            try:
                target = parsedate_to_datetime(retry_after)
                if target.tzinfo is None:
                    target = target.replace(tzinfo=timezone.utc)
                return max(0, min(60, (target - datetime.now(timezone.utc)).total_seconds()))
            except (TypeError, ValueError):
                pass
    return min(16, 2 ** retry_index)


class RestProvider:
    name = "base"

    def __init__(self, model, guard=None):
        self.model = model
        self.guard = guard or BudgetGuard(10**9, allow_over=True)
        self.throttle = RequestThrottle(integer("REQUESTS_PER_MINUTE", 10))

    def request_parts(self, system, user):
        raise NotImplementedError

    def parse(self, payload, system, user):
        raise NotImplementedError

    def generate(self, system, user):
        url, headers, body = self.request_parts(system, user)
        retry_count = 0
        for attempt in range(MAX_RETRIES + 1):
            self.throttle.wait()
            self.guard.consume()
            request = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
            started = time.perf_counter()
            try:
                with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                latency = time.perf_counter() - started
                answer, input_tokens, output_tokens, usage_source = self.parse(payload, system, user)
                finish_reason = self.finish_reason(payload)
                return {
                    "answer": answer,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "usage_source": usage_source,
                    "finish_reason": finish_reason,
                    "truncated": output_tokens >= output_token_limit() or finish_reason == "length",
                    "latency_s": latency,
                    "retry_count": retry_count,
                    "model": self.model,
                    "provider": self.name,
                }
            except HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt >= MAX_RETRIES:
                    raise ProviderError(f"{self.name} request failed with HTTP {exc.code}") from None
                time.sleep(retry_delay(exc.headers, attempt))
                retry_count += 1
            except URLError as exc:
                raise ProviderError(f"{self.name} endpoint is unavailable ({type(exc.reason).__name__})") from None
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
                raise ProviderError(f"{self.name} returned an unexpected response ({type(exc).__name__})") from None
        raise ProviderError(f"{self.name} request exhausted retries")

    def finish_reason(self, payload):
        return None


class GeminiProvider(RestProvider):
    name = "gemini"

    def request_parts(self, system, user):
        key = setting("GEMINI_API_KEY")
        if not key:
            raise ProviderError("GEMINI_API_KEY is not set in .env")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        headers = {"Content-Type": "application/json", "x-goog-api-key": key}
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": TEMPERATURE, "maxOutputTokens": output_token_limit()},
        }
        return url, headers, body

    def parse(self, payload, system, user):
        answer = "".join(part.get("text", "") for part in payload["candidates"][0]["content"]["parts"])
        usage = payload.get("usageMetadata", {})
        prompt = usage.get("promptTokenCount")
        output = usage.get("candidatesTokenCount")
        # Gemini reports thinking tokens separately; include them in billed output.
        output = (output or 0) + (usage.get("thoughtsTokenCount") or 0) if output is not None else None
        if prompt is None or output is None:
            return answer, estimate_tokens(system + user), estimate_tokens(answer), "estimate"
        return answer, prompt, output, "provider"

    def finish_reason(self, payload):
        reason = payload.get("candidates", [{}])[0].get("finishReason")
        return "length" if reason == "MAX_TOKENS" else reason


class GroqProvider(RestProvider):
    name = "groq"

    def request_parts(self, system, user):
        key = setting("GROQ_API_KEY")
        if not key:
            raise ProviderError("GROQ_API_KEY is not set in .env")
        return (
            "https://api.groq.com/openai/v1/chat/completions",
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
                "User-Agent": "daily-brew-assignment/1.0",
            },
            {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "temperature": TEMPERATURE, "max_completion_tokens": output_token_limit()},
        )

    def parse(self, payload, system, user):
        answer = payload["choices"][0]["message"]["content"] or ""
        usage = payload.get("usage", {})
        prompt, output = usage.get("prompt_tokens"), usage.get("completion_tokens")
        # completion_tokens is the provider's billed total; reasoning_tokens is its subset.
        if output is None and usage.get("completion_tokens_details"):
            output = usage["completion_tokens_details"].get("reasoning_tokens")
        if prompt is None or output is None:
            return answer, estimate_tokens(system + user), estimate_tokens(answer), "estimate"
        return answer, prompt, output, "provider"

    def finish_reason(self, payload):
        return payload.get("choices", [{}])[0].get("finish_reason")


class OllamaProvider(RestProvider):
    name = "ollama"

    def request_parts(self, system, user):
        host = setting("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        return (
            host + "/api/chat",
            {"Content-Type": "application/json"},
            {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "stream": False, "options": {"temperature": TEMPERATURE, "num_predict": output_token_limit()}},
        )

    def parse(self, payload, system, user):
        answer = payload["message"]["content"]
        prompt, output = payload.get("prompt_eval_count"), payload.get("eval_count")
        if prompt is None or output is None:
            return answer, estimate_tokens(system + user), estimate_tokens(answer), "estimate"
        return answer, prompt, output, "provider"

    def finish_reason(self, payload):
        return payload.get("done_reason")


def create_provider(guard=None):
    name = (setting("LLM_PROVIDER", "") or "").strip().lower()
    model = model_name()
    classes = {"gemini": GeminiProvider, "groq": GroqProvider, "ollama": OllamaProvider}
    if name not in classes:
        raise ProviderError("Set LLM_PROVIDER to gemini, groq, or ollama in .env")
    return classes[name](model, guard=guard)
