import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import live_provider


class LiveBudgetTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        db = Path(directory) / "calls.sqlite"
        live_provider.initialize(db)
        self.enterContext(patch.dict(os.environ, XAI_SMOKE_CASE="synthetic", XAI_SMOKE_DB=str(db)))
        self.request = self.enterContext(patch.object(live_provider, "request"))

    def test_complete_rendered_input_and_exact_reservation(self):
        self.request.side_effect = [
            {"totalTokens": 7808},
            {"candidates": [{"content": {"parts": [{"text": "OK"}]}, "finishReason": "STOP"}]},
        ]
        self.assertEqual(live_provider.call_gemini("observation", system="schema"), "OK")
        count_call, generation_call = self.request.call_args_list
        self.assertEqual(count_call.args[1]["contents"], generation_call.args[1]["contents"])
        self.assertEqual(count_call.args[1]["contents"][0]["parts"][0]["text"], "schema\n\nobservation")
        self.assertEqual(generation_call.args[1]["generationConfig"]["maxOutputTokens"], 192)
        with self.assertRaises(live_provider.BudgetBlocked):
            live_provider.call_gemini("another request")
        self.assertEqual(self.request.call_count, 2)

    def test_missing_count_never_generates(self):
        self.request.return_value = {}
        with self.assertRaises(live_provider.BudgetBlocked):
            live_provider.call_gemini("unknown count")
        self.assertEqual(self.request.call_count, 1)

    def test_failed_transport_consumes_an_attempt(self):
        self.request.side_effect = [{"totalTokens": 2}, RuntimeError("transport failure")]
        with patch.object(live_provider, "MAX_ATTEMPTS", 1):
            with self.assertRaises(RuntimeError):
                live_provider.call_gemini("first attempt")
            with self.assertRaises(live_provider.BudgetBlocked):
                live_provider.call_gemini("second attempt")
        self.assertEqual(self.request.call_count, 2)
