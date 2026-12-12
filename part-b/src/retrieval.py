"""Small BM25 retriever with explicit phrase aliases and pinned safety context."""

import json
import math
import os
import re
from collections import Counter

from src.kb import KB_DIR, load_entries


ALIASES_FILE = os.path.join(os.path.dirname(__file__), "aliases.json")
TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
SAFETY_TERMS = {
    "pregnant", "pregnancy", "garbhavati", "heart", "condition", "medical",
    "medicine", "medication", "doctor", "health", "safe", "safety",
}


def tokenize(text):
    return TOKEN_RE.findall(text.lower())


def load_aliases(filename=ALIASES_FILE):
    with open(filename, encoding="utf-8") as source:
        return json.load(source)


def expand_query(query, aliases=None):
    aliases = aliases if aliases is not None else load_aliases()
    lowered = query.lower()
    added = []
    pinned_ids = set()
    for phrase, expansion in aliases.items():
        if phrase in lowered:
            added.extend(expansion["terms"])
            pinned_ids.update(expansion.get("ids", []))
    return tokenize(query + " " + " ".join(added)), pinned_ids


def is_health_question(query):
    words = set(tokenize(query))
    return bool(words & SAFETY_TERMS)


class BM25:
    def __init__(self, entries, aliases=None, k1=1.5, b=0.75):
        self.entries = list(entries)
        self.aliases = aliases if aliases is not None else load_aliases()
        self.k1, self.b = k1, b
        alias_terms = {entry["id"]: [] for entry in self.entries}
        for expansion in self.aliases.values():
            for entry_id in expansion.get("ids", []):
                if entry_id in alias_terms:
                    alias_terms[entry_id].extend(expansion["terms"])
        self.documents = [
            tokenize(entry["topic"] + " " + entry["text"] + " " + " ".join(alias_terms[entry["id"]]))
            for entry in self.entries
        ]
        self.lengths = [len(document) for document in self.documents]
        self.average_length = sum(self.lengths) / max(1, len(self.lengths))
        self.term_frequencies = [Counter(document) for document in self.documents]
        self.document_frequency = Counter()
        for terms in self.term_frequencies:
            self.document_frequency.update(terms.keys())

    def scores(self, query_tokens):
        count = len(self.documents)
        scores = [0.0] * count
        for term in set(query_tokens):
            df = self.document_frequency.get(term, 0)
            if not df:
                continue
            inverse_frequency = math.log(1 + (count - df + 0.5) / (df + 0.5))
            for index, frequencies in enumerate(self.term_frequencies):
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                length_factor = 1 - self.b + self.b * self.lengths[index] / max(1, self.average_length)
                scores[index] += inverse_frequency * frequency * (self.k1 + 1) / (
                    frequency + self.k1 * length_factor
                )
        return scores

    def retrieve(self, query, k=3):
        tokens, alias_pins = expand_query(query, self.aliases)
        scores = self.scores(tokens)
        by_id = {entry["id"]: (score, entry) for entry, score in zip(self.entries, scores)}
        medical_pin = is_health_question(query)
        pins = set(alias_pins)
        if medical_pin:
            pins.add("kb-003")
        pin_order = (["kb-003"] if medical_pin else []) + sorted(pins - ({"kb-003"} if medical_pin else set()))
        pin_entries = [by_id[item][1] for item in pin_order if item in by_id]
        # Pins consume slots so even medical prompts stay at the configured top-k.
        selected_ids = {item["id"] for item in pin_entries}
        ranked = sorted(
            ((score, entry) for score, entry in zip(scores, self.entries) if score > 0 and entry["id"] not in selected_ids),
            key=lambda pair: (-pair[0], pair[1]["id"]),
        )
        chosen = pin_entries[:k]
        for _score, entry in ranked:
            if len(chosen) >= k:
                break
            chosen.append(entry)
        return chosen


def default_retriever():
    return BM25(load_entries(KB_DIR))


def recall_at_k(retriever, questions_to_ids, k=3):
    hits = total = 0
    for question, expected_ids in questions_to_ids.items():
        expected = set(expected_ids)
        if not expected:
            continue
        total += len(expected)
        hits += len(expected & {item["id"] for item in retriever.retrieve(question, k=k)})
    return hits / total if total else 0.0
