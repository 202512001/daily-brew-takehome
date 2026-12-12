"""Independently recompute README metrics from raw Part B results."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT.parent / "README.md"

def load(name):
    return json.loads((ROOT / f"results_{name}.json").read_text(encoding="utf-8"))

def main():
    pricing = json.loads((ROOT / "config/pricing.json").read_text(encoding="utf-8"))
    readme = README.read_text(encoding="utf-8")
    table = readme.split("<!-- BREW_BUDDY_MAIN_TABLE_START -->", 1)[1].split("<!-- BREW_BUDDY_MAIN_TABLE_END -->", 1)[0]
    mismatches = []
    for name, label in (("baseline", "Baseline"), ("mine", "Mine")):
        result = load(name)
        rows = result["questions"]
        calls = [call for row in rows for call in row["calls"]]
        llm = [call for row in rows for call in row["calls"] if not call.get("bypassed") and not call.get("cache_hit")]
        averages = {key: sum(call.get(field, 0) for call in calls) / len(calls) for key, field in (("input", "input_tokens"), ("output", "output_tokens"), ("latency", "latency_s"))}
        averages["cost"] = ((averages["input"] * pricing["input_usd_per_m"] + averages["output"] * pricing["output_usd_per_m"]) / 1_000_000) * pricing["usd_inr"] * 1000
        llm_avgs = {key: sum(call.get(field, 0) for call in llm) / len(llm) for key, field in (("input", "input_tokens"), ("output", "output_tokens"), ("latency", "latency_s"))}
        print(f"{label}: all-question averages (n={len(calls)} recorded responses)")
        for key, value in averages.items(): print(f"  {key}: {value:.6f}")
        print(f"{label}: LLM-only averages (n={len(llm)} responses)")
        for key, value in llm_avgs.items(): print(f"  {key}: {value:.6f}")
        print(f"{label}: per-question average tokens")
        for row in rows:
            qs = row["calls"]
            if not qs: continue
            i = sum(c.get("input_tokens", 0) for c in qs) / len(qs)
            o = sum(c.get("output_tokens", 0) for c in qs) / len(qs)
            print(f"  {row['question'][:72]}: input={i:.3f}, output={o:.3f}")
        match = re.search(rf"\| {label} \| ([0-9.]+) \| ([0-9.]+) \| ([0-9.]+) \| ([0-9.]+) \|", table)
        expected = [averages["input"], averages["output"], averages["cost"], averages["latency"]]
        if not match:
            mismatches.append(f"{label}: README row missing")
        else:
            actual = [float(x) for x in match.groups()]
            for field, got, want in zip(("input", "output", "cost", "latency"), actual, expected):
                if round(want, 1 if field in ("input", "output") else 2 if field == "cost" else 3) != got:
                    mismatches.append(f"{label} {field}: README={got}, recomputed={want}")
    print("README comparison: " + ("MATCH" if not mismatches else "MISMATCH"))
    for item in mismatches: print("  " + item)

if __name__ == "__main__": main()
