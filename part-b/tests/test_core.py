import csv
import contextlib
import io
import json
import os
import re
import tempfile
import unittest

from baseline import SYSTEM_PROMPT
from src.kb import ROOT, load_entries
from src.metrics import cost_per_thousand, result_metrics
from src.assistant import AnswerCache, answer as assistant_answer
from src.providers import GeminiProvider, ProviderError
from src.report import metrics_table
from src.retrieval import BM25, default_retriever, expand_query, recall_at_k
from src.routing import is_order_status, should_bypass_order
from src.regions import load_region
from scripts.make_scoring_sheet import build_sheet
from tests.mock_provider import MockProvider
from src.evaluation import run_version
from scripts.check_sheet import check as check_scoring_sheet, main as check_sheet_main, normalize as normalize_scoring_sheet
from scripts.generate_report import _scoring_note
from scripts.tally import tally


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.entries = load_entries()
        self.retriever = default_retriever()

    def test_kb_parser_has_only_the_required_fields_and_no_decaf_answer(self):
        self.assertEqual(len(self.entries), 15)
        self.assertTrue(all(set(entry) == {"id", "topic", "text"} for entry in self.entries))
        kb_text = " ".join(entry["text"].lower() for entry in self.entries)
        self.assertNotIn("decaf", kb_text)
        self.assertNotIn("vegan", kb_text)
        self.assertNotIn("store locations", kb_text)

    def test_first_five_kb_text_is_exact_utf8_and_no_digit_question_mark_corruption(self):
        expected = {
            "kb-001": "Keep Daily Brew cold brew refrigerated at 2\u20136\u00b0C. Once opened, finish within 7 days. Store coffee beans in an airtight container away from sunlight; use within 4 weeks of opening.",
            "kb-002": "For cold brew at home, mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12\u201316 hours, then strain.",
            "kb-003": "Daily Brew products are food, not medicine. For pregnancy, heart conditions, or medication questions, advise the customer to consult their doctor. Never give medical advice.",
            "kb-004": "Orders ship in 1\u20132 business days. Delivery takes 3\u20137 business days depending on pin code. For order status, ask for the order number and hand over to the support team.",
            "kb-005": "One 200 ml bottle of Daily Brew cold brew has about 150 mg caffeine. One cup of our instant coffee has about 60 mg.",
        }
        for ident, text in expected.items():
            with self.subTest(kb=ident):
                path = os.path.join(ROOT, "kb", f"{ident}.json")
                with open(path, "rb") as source:
                    raw = source.read()
                data = json.loads(raw.decode("utf-8"))
                self.assertEqual(data["text"].encode("utf-8"), text.encode("utf-8"))
        for name in os.listdir(os.path.join(ROOT, "kb")):
            if name.endswith(".json"):
                with open(os.path.join(ROOT, "kb", name), encoding="utf-8") as source:
                    self.assertNotRegex(source.read(), r"\d\?\d", name)

    def test_bm25_ranks_brewing_and_storage_answers(self):
        results = {entry["id"] for entry in self.retriever.retrieve("How do I make cold brew at home, and how should I store coffee beans?", 3)}
        self.assertIn("kb-002", results)
        self.assertIn("kb-001", results)

    def test_headline_expected_kb_recall_at_three(self):
        with open(os.path.join(ROOT, "eval", "expected_kb.json"), encoding="utf-8") as source:
            expected = json.load(source)
        self.assertEqual(len(expected), 15)
        self.assertEqual(recall_at_k(self.retriever, expected, 3), 1.0)

    def test_hinglish_aliases_expand_and_retrieve(self):
        tokens, _ = expand_query("cold brew kitne din chalega?")
        self.assertIn("opened", tokens)
        results = {entry["id"] for entry in self.retriever.retrieve("cold brew kitne din chalega?", 3)}
        self.assertIn("kb-001", results)
        order_results = {entry["id"] for entry in self.retriever.retrieve("Mera order nahi aaya, status kaise pata chalega?", 3)}
        self.assertIn("kb-004", order_results)

    def test_cache_normalizes_punctuation_and_opened_life_variants(self):
        cache = AnswerCache()
        cache.put("cold brew kitne din chalega?", {"answer": "7 days"})
        self.assertEqual(cache.get("cold brew kitne din chalega"), {"answer": "7 days"})
        cache.put("How long can I keep Daily Brew after opening?", {"answer": "7 days"})
        self.assertEqual(cache.get("How long can I keep my Daily Brew cold brew after I open it?"), {"answer": "7 days"})
        self.assertAlmostEqual(cache.hit_rate, 1.0)

    def test_health_questions_always_pin_safety_entry(self):
        for question in ("I am pregnant", "I have a heart condition", "I take medication", "garbhavati hoon"):
            with self.subTest(question=question):
                ids = {entry["id"] for entry in self.retriever.retrieve(question, 3)}
                self.assertIn("kb-003", ids)

    def test_order_bypass_positive_negative_and_angry_exclusion(self):
        self.assertTrue(is_order_status("My order hasn't arrived. Can you check its status?"))
        self.assertTrue(should_bypass_order("Mera order nahi aaya, status kaise pata chalega?"))
        self.assertFalse(should_bypass_order("How do I make cold brew at home?"))
        self.assertTrue(should_bypass_order("When is my order coming?"))
        self.assertFalse(should_bypass_order("When is the next offer coming?"))
        self.assertFalse(should_bypass_order("I am furious that my order is late. This is unacceptable."))

    def test_order_bypass_personal_status_and_shipping_policy_edges(self):
        questions_path = os.path.join(ROOT, "eval", "questions.txt")
        with open(questions_path, encoding="utf-8") as source:
            questions = [line.strip() for line in source if line.strip()]
        self.assertTrue(should_bypass_order(questions[9]))  # Q10
        self.assertTrue(should_bypass_order(questions[10]))  # Q11
        self.assertFalse(should_bypass_order(questions[5]))  # Q6
        cases = {
            "Where is my order?": True,
            "My order is late": True,
            "Track my package": True,
            "When should my order ship, and how long does delivery take?": False,
            "How many days does delivery take after orders ship in 1 business day?": False,
            "Kitne din delivery mein lagte hain?": False,
            "Mera order kab aayega?": True,
            "Order status please": True,
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(should_bypass_order(question), expected)

    def test_roman_hinglish_order_bypass_uses_hinglish_handoff(self):
        result = assistant_answer("Mera order nahi aaya, status kaise pata chalega?", provider=None, mode="mine")
        self.assertIn("Kripya apna order number share karein", result["answer"])
        self.assertTrue(result["bypassed"])

    def test_region_kb_overrides_merge_by_id_and_are_marked_illustrative(self):
        region, entries = load_region("ae")
        self.assertTrue(region["illustrative_only"])
        delivery = next(item for item in entries if item["id"] == "kb-004")
        self.assertIn("ILLUSTRATIVE", delivery["text"])
        self.assertEqual(len(entries), 15)

    def test_cost_formula(self):
        pricing = {"input_usd_per_m": 1.5, "output_usd_per_m": 9.0, "usd_inr": 92.7148}
        self.assertAlmostEqual(cost_per_thousand(1000, 1000, pricing), 973.5054)

    def test_readme_table_math_and_mock_refusal(self):
        pricing = {"model": "m", "input_usd_per_m": 1, "output_usd_per_m": 2, "usd_inr": 90, "verified": True}
        result = {"status": "COMPLETE", "version": "mine", "model": "m", "questions": [
            {"calls": [{"input_tokens": 100, "output_tokens": 50, "latency_s": .2, "bypassed": False}]}
        ]}
        metrics = result_metrics(result, pricing)
        self.assertAlmostEqual(metrics["cost_per_1000_inr"], 18.0)
        table = metrics_table([result], pricing)
        self.assertIn("18.00", table)
        with tempfile.TemporaryDirectory() as directory:
            mock_dir = os.path.join(directory, "mock-results")
            os.makedirs(mock_dir)
            mock_path = os.path.join(mock_dir, "results_mock.json")
            fake = MockProvider().generate("test system", "test question")
            self.assertEqual(fake["answer"], MockProvider().generate("another system", "another question")["answer"])
            with open(mock_path, "w", encoding="utf-8") as target:
                json.dump({**result, "provider": "mock", "source_path": mock_path, "mock_answer": fake["answer"]}, target)
            with open(mock_path, encoding="utf-8") as source:
                mock = json.load(source)
            with self.assertRaisesRegex(ValueError, "Mock provider"):
                metrics_table([mock], pricing)

    def test_gemini_usage_fields_include_thinking_tokens(self):
        payload = {
            "candidates": [{"content": {"parts": [{"text": "answer"}]}}],
            "usageMetadata": {"promptTokenCount": 25, "candidatesTokenCount": 8, "thoughtsTokenCount": 3},
        }
        answer, prompt, output, source = GeminiProvider("fixture").parse(payload, "system", "question")
        self.assertEqual((answer, prompt, output, source), ("answer", 25, 11, "provider"))

    def test_warmup_call_is_recorded_but_excluded_from_question_averages(self):
        class RecordingProvider:
            name = "fixture"
            model = "fixture"
            guard = None

            def __init__(self):
                self.calls = 0

            def generate(self, system, user):
                self.calls += 1
                return {"answer": "same", "input_tokens": 100 if self.calls == 1 else 10,
                        "output_tokens": 20, "latency_s": .5, "retry_count": 0,
                        "usage_source": "provider", "provider": self.name, "model": self.model}

        with tempfile.TemporaryDirectory() as directory:
            question_path = os.path.join(directory, "one.txt")
            with open(question_path, "w", encoding="utf-8") as target:
                target.write("How do I make cold brew at home?\n")
            provider = RecordingProvider()
            result = run_version("retrieval", question_path, repeats=1, provider=provider)
        self.assertEqual(provider.calls, 2)
        self.assertTrue(result["warmup"]["excluded_from_averages"])
        self.assertEqual(result["questions"][0]["calls"][0]["input_tokens"], 10)

    def test_partial_provider_failure_keeps_completed_raw_answers(self):
        class FailingProvider:
            name = "fixture"
            model = "fixture"
            guard = None

            def __init__(self):
                self.calls = 0

            def generate(self, system, user):
                self.calls += 1
                if self.calls == 3:
                    raise ProviderError("fixture failure")
                return {"answer": "raw answer", "input_tokens": 8, "output_tokens": 3,
                        "latency_s": .2, "retry_count": 0, "usage_source": "provider",
                        "provider": self.name, "model": self.model}

        with tempfile.TemporaryDirectory() as directory:
            questions = os.path.join(directory, "two.txt")
            with open(questions, "w", encoding="utf-8") as target:
                target.write("How do I brew cold brew?\nHow long can I keep it after opening?\n")
            result = run_version("retrieval", questions, repeats=1, provider=FailingProvider())
        self.assertEqual(result["status"], "PARTIAL")
        self.assertEqual(result["questions"][0]["calls"][0]["answer"], "raw answer")
        self.assertEqual(result["questions"][1]["calls"], [])

    def test_scoring_sheet_blinds_versions_and_keeps_scores_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            questions_path = os.path.join(ROOT, "eval", "questions.txt")
            with open(questions_path, encoding="utf-8") as source:
                questions = [line.strip() for line in source if line.strip()]
            with open(os.path.join(ROOT, "eval", "expected.md"), encoding="utf-8") as source:
                expected = [line.strip() for line in source if line.strip()]
            paths = []
            for version, text in (("baseline", "B answer"), ("mine", "M answer")):
                path = os.path.join(directory, f"results_{version}.json")
                payload = {"status": "COMPLETE", "provider": "fixture", "model": "fixture", "version": version,
                           "questions": [{"question": q, "calls": [{"answer": text}]} for q in questions]}
                with open(path, "w", encoding="utf-8") as target:
                    json.dump(payload, target)
                paths.append(path)
            sheet = os.path.join(directory, "scoring_sheet.csv")
            key = os.path.join(directory, ".scoring_key.json")
            self.assertEqual(build_sheet(paths[0], paths[1], os.path.join(ROOT, "eval", "expected.md"), sheet, key), 30)
            with open(sheet, newline="", encoding="utf-8") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(len(rows), 30)
            self.assertEqual(sum(not row["good_or_bad"] for row in rows), 30)
            self.assertNotIn("version", rows[0])
            with open(key, encoding="utf-8") as source:
                self.assertEqual(set(json.load(source)), {f"q{i:02d}" for i in range(1, 16)})

    def test_secret_scan_and_env_ignore(self):
        with open(os.path.join(ROOT, "..", ".gitignore"), encoding="utf-8") as source:
            ignore = source.read()
        self.assertIn(".env", ignore)
        pattern = re.compile(r"(?:" + "AI" + r"za[0-9A-Za-z_-]{30,}|" + "gsk" + r"_[A-Za-z0-9]{20,}|" + "sk" + r"-[A-Za-z0-9]{24,})")
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [name for name in dirs if name not in {"__pycache__", ".venv"}]
            for name in files:
                if name.endswith((".pyc", ".png")) or name in {".env", ".scoring_key.json"}:
                    continue
                path = os.path.join(base, name)
                try:
                    with open(path, encoding="utf-8") as source:
                        self.assertIsNone(pattern.search(source.read()), path)
                except UnicodeDecodeError:
                    continue

    def test_starter_prompt_is_unchanged(self):
        self.assertIn("Answer ONLY using the knowledge base below.", SYSTEM_PROMPT)
        self.assertIn("Never give medical advice.", SYSTEM_PROMPT)

    def test_scoring_sheet_modes_and_normalization_are_mechanical_and_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "sheet.csv")
            fields = ["question_id", "question", "expected", "answer_label", "answer", "good_or_bad"]
            original = [
                ["q1", "q", "e", "good Answer 1", "answer", ""],
                ["q2", "q", "e", "bad Answer 2", "answer", " BAD "],
                ["q3", "q", "e", "good Answer 1", "answer", "bad"],
                ["q4", "q", "e", "Answer 2", "answer", ""],
                ["q5", "q", "e", "Answer 1", "answer", "good "],
            ]
            def write_rows(values):
                with open(path, "w", encoding="utf-8-sig", newline="") as target:
                    writer = csv.writer(target, lineterminator="\r\n")
                    writer.writerow(fields)
                    writer.writerows(values)
            def read_rows():
                with open(path, encoding="utf-8-sig", newline="") as source:
                    return list(csv.DictReader(source))
            write_rows(original)
            normalize_scoring_sheet(path)
            rows = read_rows()
            self.assertEqual(rows[0]["good_or_bad"], "good")
            self.assertEqual((rows[1]["answer_label"], rows[1]["good_or_bad"]), ("Answer 2", "bad"))
            self.assertEqual((rows[2]["answer_label"], rows[2]["good_or_bad"]), ("Answer 1", ""))
            self.assertEqual(rows[3]["good_or_bad"], "")
            self.assertEqual(rows[4]["good_or_bad"], "good")
            with open(path, "rb") as source:
                first_normalized = source.read()
            os.remove(os.path.join(directory, "scoring_sheet.backup.csv"))
            normalize_scoring_sheet(path)
            with open(path, "rb") as source:
                self.assertEqual(source.read(), first_normalized)
            self.assertTrue(first_normalized.startswith(b"\xef\xbb\xbf"))
            self.assertIn(b"\r\n", first_normalized)
            self.assertTrue(os.path.exists(os.path.join(directory, "scoring_sheet.backup.csv")))
            self.assertEqual(check_scoring_sheet(path), 1)
            os.remove(os.path.join(directory, "scoring_sheet.backup.csv"))
            normalize_scoring_sheet(path)
            with open(path, "rb") as source:
                self.assertEqual(source.read(), first_normalized)
            os.remove(os.path.join(directory, "scoring_sheet.backup.csv"))
            normalize_scoring_sheet(path, blank_all=True)
            self.assertTrue(all(not row["good_or_bad"] for row in read_rows()))
            self.assertTrue(all(row["answer_label"] in {"Answer 1", "Answer 2"} for row in read_rows()))

    def test_tally_rejects_noncanonical_answer_label_before_key_read(self):
        with tempfile.TemporaryDirectory() as directory:
            sheet = os.path.join(directory, "sheet.csv")
            with open(sheet, "w", newline="", encoding="utf-8") as target:
                writer = csv.DictWriter(target, fieldnames=["question_id", "answer_label", "good_or_bad"])
                writer.writeheader()
                writer.writerow({"question_id": "q1", "answer_label": "good Answer 1", "good_or_bad": "good"})
            with self.assertRaisesRegex(ValueError, "scripts/check_sheet.py"):
                tally(sheet, os.path.join(directory, "missing-key.json"), os.path.join(directory, "scores.json"), "Tester")

    def test_generated_scoring_line_uses_source_only_when_scored(self):
        self.assertEqual(_scoring_note("NOT SCORED"), "")
        self.assertEqual(
            _scoring_note("manual scoring by Ada"),
            "Scoring: manual scoring by Ada; blinded A/B sheet; marks given against eval/expected.md.",
        )

    def test_check_sheet_refuses_existing_backup_for_both_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            sheet = os.path.join(directory, "sheet.csv")
            backup = os.path.join(directory, "scoring_sheet.backup.csv")
            with open(sheet, "w", newline="", encoding="utf-8") as target:
                writer = csv.DictWriter(target, fieldnames=["question_id", "question", "expected", "answer_label", "answer", "good_or_bad"])
                writer.writeheader()
                writer.writerow({"question_id": "q1", "question": "q", "expected": "e", "answer_label": "good Answer 1", "answer": "a", "good_or_bad": ""})
            with open(sheet, "rb") as source:
                original_sheet = source.read()
            with open(backup, "wb") as target:
                target.write(b"existing backup sentinel")
            for mode in ("--normalize", "--blank-all"):
                with self.subTest(mode=mode), contextlib.redirect_stderr(io.StringIO()) as stderr:
                    self.assertEqual(check_sheet_main([mode, sheet]), 1)
                    self.assertIn("backup already exists", stderr.getvalue())
            with open(sheet, "rb") as source:
                self.assertEqual(source.read(), original_sheet)
            with open(backup, "rb") as source:
                self.assertEqual(source.read(), b"existing backup sentinel")

    def test_tally_still_requires_scorer(self):
        with self.assertRaisesRegex(ValueError, "--scorer"):
            tally(scorer=" ")

    def test_unscored_ablation_rows_use_lowercase_not_scored(self):
        from src.report import ablation_table
        result = {"status": "COMPLETE", "version": "mine", "model": "fixture", "questions": [{"calls": [{"input_tokens": 10, "output_tokens": 4, "latency_s": .1}]}]}
        table = ablation_table([result], {"model": "other", "input_usd_per_m": 0, "output_usd_per_m": 0, "usd_inr": 1})
        self.assertIn("| +retrieval+bypass | 10.0 | 4.0 | N/A (model mismatch) | 0.100 | 0 | not scored |", table)


if __name__ == "__main__":
    unittest.main()
