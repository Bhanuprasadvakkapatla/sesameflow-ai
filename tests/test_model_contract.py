"""Provider contract and recovery checks. No model server or network required."""
import unittest
from unittest.mock import patch
from app import ai


class ModelContractTest(unittest.TestCase):
    def test_conflict_never_decided_by_keyword_count(self):
        for mode in ("local", "ml", "rules"):
            with patch.dict("os.environ", MODEL_MODE=mode), patch("app.ai.local_json") as llm:
                result = ai.plan("Review course taxonomy tags and invoices")
                self.assertEqual(result["intent"], "clarify")
                llm.assert_not_called()

    def test_single_schema_repair(self):
        with patch.dict("os.environ", MODEL_MODE="local"), patch(
                "app.ai.local_json", side_effect=[ValueError("invalid"), ai.Route(route="sales")]) as llm:
            result = ai.plan("Check CRM")
        stats = result["planner_stats"]
        self.assertEqual(result["mode"], "local")
        self.assertEqual((stats["attempts"], stats["invalid_outputs"], stats["valid"]), (2, 1, True))
        self.assertLessEqual(llm.call_args_list[1].args[2], llm.call_args_list[0].args[2])

    def test_repair_exhaustion_renders_verified_examples(self):
        with patch("app.ai.local_json", return_value=ai.Focus(indices=[42])) as llm:
            result = ai.explain({"findings":[{"rule":"S-04","severity":"high","message":"Check stage"}]}, "local")
        self.assertEqual(llm.call_count, 2)
        self.assertEqual(result["evidence_indices"], [0])
        self.assertFalse(result["explainer_stats"]["valid"])
        self.assertEqual(result["explainer_stats"]["invalid_outputs"], 2)
        self.assertEqual(result["mode"], "rules_fallback")

    def test_timeout_never_retried(self):
        with patch.dict("os.environ", MODEL_MODE="local"), patch("app.ai.local_json", side_effect=TimeoutError):
            result = ai.plan("Review invoices")
        self.assertTrue(result["planner_stats"]["timeout"])
        self.assertEqual(result["planner_stats"]["attempts"], 1)
        self.assertEqual(result["workflow"], "finance")

    def test_untrusted_provider_never_contacted(self):
        with patch.dict("os.environ", MODEL_MODE="local", MODEL_BASE_URL="https://example.invalid"), \
                patch("app.ai.local_json") as llm:
            result = ai.plan("Check pipeline")
        llm.assert_not_called()
        self.assertEqual(result["mode"], "rules_fallback")
