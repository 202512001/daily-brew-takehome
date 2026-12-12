"""Read local .env configuration without printing values or adding dependencies."""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_dotenv(filename=None):
    filename = filename or os.path.join(ROOT, ".env")
    if not os.path.isfile(filename):
        return
    with open(filename, encoding="utf-8") as source:
        for line in source:
            clean = line.strip()
            if not clean or clean.startswith("#") or "=" not in clean:
                continue
            key, value = clean.split("=", 1)
            key, value = key.strip(), value.strip().strip("\"'")
            if key and key not in os.environ:
                os.environ[key] = value


def setting(name, default=None):
    load_dotenv()
    return os.environ.get(name, default)


def integer(name, default, minimum=1):
    raw = setting(name)
    if raw is None:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def model_name():
    value = setting("LLM_MODEL")
    if not value or value == "YOUR_MODEL_ID":
        raise ValueError("Set LLM_MODEL in .env to a currently supported provider model id")
    return value
