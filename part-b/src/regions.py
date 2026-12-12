"""Merge small country-specific text overrides onto the shared base KB."""

import json
import os

from src.kb import ROOT, load_entries


def load_region(region_code, config_file=None):
    config_file = config_file or os.path.join(ROOT, "config", "regions.json")
    with open(config_file, encoding="utf-8") as source:
        config = json.load(source)
    region = config["regions"][region_code]
    merged = {item["id"]: dict(item) for item in load_entries()}
    for entry_id, patch in region.get("kb_overrides", {}).items():
        if entry_id not in merged:
            raise ValueError(f"Region override refers to unknown KB id {entry_id}")
        merged[entry_id].update(patch)
    return region, list(merged.values())
