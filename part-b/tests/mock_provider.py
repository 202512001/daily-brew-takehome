"""A deterministic fake that is imported only by offline unit tests."""


class MockProvider:
    name = "mock"
    model = "offline-fixture"

    def __init__(self):
        self.guard = None

    def generate(self, system, user):
        return {
            "answer": "MOCK ONLY: I would answer from the supplied test fixture.",
            "input_tokens": 12,
            "output_tokens": 10,
            "usage_source": "mock",
            "latency_s": 0.001,
            "retry_count": 0,
            "model": self.model,
            "provider": self.name,
        }
