import unittest

from service.agents import CF, RAG, SHAP, coordinate, score_claims, specialist_claims, verify


class SpecialistTests(unittest.TestCase):
    def test_coordinator_respects_availability_and_previous_work(self):
        question = "Give a comprehensive explanation."
        self.assertEqual(coordinate(question, (SHAP, RAG), (SHAP,)), RAG)
        self.assertEqual(coordinate(question, (SHAP,), (SHAP,)), "finish")
        self.assertEqual(coordinate("What wording would shift it?", (CF, SHAP), ()), CF)

    def test_verifier_repairs_unsupported_model_assertion(self):
        evidence = {SHAP: {"data": {"risk_tokens": [{"token": "tired"}]}}}
        repaired, ids, status = verify("The model identified an unsupported diagnosis.", evidence)
        self.assertEqual(status, "repaired")
        self.assertEqual(ids, ["explain_shap:1"])
        self.assertEqual(score_claims(repaired, evidence), {"supported": 1, "scored": 1})
        original = specialist_claims(evidence)[0].text
        self.assertEqual(verify(original, evidence)[2], "verified")

    def test_nonflipping_rewrite_is_not_a_supported_claim(self):
        evidence = {CF: {"data": {"best_cf": {"text": "Rested.", "flip_success": False}}}}
        self.assertEqual(verify("The model changed its prediction.", evidence)[2], "abstained")
