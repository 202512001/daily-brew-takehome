"""Load the deliberately small JSON knowledge base."""

import glob
import json
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB_DIR = os.path.join(ROOT, "kb")


def load_entries(kb_dir=KB_DIR):
    entries = []
    seen = set()
    for filename in sorted(glob.glob(os.path.join(kb_dir, "*.json"))):
        with open(filename, encoding="utf-8") as source:
            item = json.load(source)
        if set(item) != {"id", "topic", "text"}:
            raise ValueError(f"{os.path.basename(filename)} must contain only id, topic, text")
        if item["id"] in seen:
            raise ValueError(f"duplicate KB id: {item['id']}")
        seen.add(item["id"])
        entries.append(item)
    if not entries:
        raise ValueError(f"No KB entries found in {kb_dir}")
    return entries


def format_entries(entries):
    return "\n".join(f"[{item['id']} | {item['topic']}] {item['text']}" for item in entries)


def load_kb():
    """Compatibility helper: sorted KB text as required by the starter."""
    return format_entries(load_entries())
