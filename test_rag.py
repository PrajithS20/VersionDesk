import json
import unittest

from index_manual import CORPUS_FILE
from rag import ManualIndex, RagAssistant


class RagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = ManualIndex(json.loads(CORPUS_FILE.read_text(encoding="utf-8")))

    @classmethod
    def tearDownClass(cls):
        cls.index.db.close()

    def test_index_filters_versions_and_finds_version_specific_headings(self):
        for version, fragment in (("4.2", "#properties"), ("4.5", "#inputs")):
            with self.subTest(version=version):
                results = self.index.find("Where is the HDR control?", version)
                self.assertTrue(all(section["version"] == version for section in results))
                self.assertTrue(results[0]["url"].endswith("denoise.html" + fragment))

    def test_citations_are_resolved_from_retrieved_passages(self):
        def generate(payload):
            data = json.loads(payload)
            self.assertEqual(data["selected_version"], "4.5")
            section = next(p for p in data["passages"] if p["title"] == "Despeckle Node — Overview")
            return json.dumps({"action": "answer", "text": "It smooths noise in simpler areas.",
                               "source_ids": [section["id"]]})

        reply = RagAssistant(self.index, generate).respond("What does Despeckle do?", "4.5")
        self.assertEqual(reply.action, "answer")
        self.assertEqual(reply.sources, (
            "https://docs.blender.org/manual/en/4.5/compositing/types/filter/despeckle.html#despeckle-node",
        ))

    def test_invalid_citations_are_rejected(self):
        for ids in (["S900"], []):
            with self.subTest(ids=ids):
                assistant = RagAssistant(self.index, lambda _: json.dumps(
                    {"action": "answer", "text": "An unverified claim.", "source_ids": ids}
                ))
                reply = assistant.respond("What does HDR do?")
                self.assertEqual(reply.action, "abstain")
                self.assertFalse(reply.sources)

    def test_answer_supported_by_only_one_release_asks_for_version(self):
        assistant = RagAssistant(self.index, lambda _: json.dumps({
            "action": "answer", "text": "HDR is under Properties.", "source_ids": ["S1"],
        }))
        reply = assistant.respond("What does HDR do?")
        self.assertEqual(reply.action, "clarify_version")
        self.assertFalse(reply.sources)

    def test_identical_passages_can_support_a_shared_answer(self):
        def generate(payload):
            overview = json.loads(payload)["passages"][0]
            self.assertEqual(set(overview["versions"]), {"4.2", "4.5"})
            return json.dumps({"action": "answer", "text": "It smooths noise in simpler areas.",
                               "source_ids": [overview["id"]]})

        reply = RagAssistant(self.index, generate).respond("What does Despeckle do?")
        self.assertEqual(reply.action, "answer")
        self.assertEqual(len(reply.sources), 2)

    def test_albedo_definition_uses_the_same_excerpt_in_both_versions(self):
        def generate(payload):
            entry, = json.loads(payload)["passages"]
            self.assertEqual(set(entry["versions"]), {"4.2", "4.5"})
            self.assertTrue(entry["text"].startswith("Albedo\n"))
            self.assertNotIn("HDR", entry["text"])
            self.assertIn("Open Image Denoise — Albedos", entry["text"])
            return json.dumps({"action": "answer", "text": "Albedo is an optional render pass.",
                               "source_ids": [entry["id"]]})

        reply = RagAssistant(self.index, generate).respond("Albedo what is it?")
        self.assertEqual(reply.action, "answer")
        self.assertEqual(len(reply.sources), 3)

    def test_clarification_requires_missing_version(self):
        assistant = RagAssistant(self.index, lambda _: '{"action":"clarify_version"}')
        self.assertEqual(assistant.respond("Where is HDR?").action, "clarify_version")
        self.assertEqual(assistant.respond("Where is HDR?", "4.2").action, "abstain")

    def test_documented_location_change_asks_for_version_before_generation(self):
        def unexpected_generation(_):
            self.fail("Different manual section headings already establish ambiguity.")

        assistant = RagAssistant(self.index, unexpected_generation)
        self.assertEqual(assistant.respond("Where is the HDR control?").action, "clarify_version")

    def test_no_candidate_passages_skips_generation(self):
        def unexpected_generation(_):
            self.fail("Generation should be skipped without candidates.")

        assistant = RagAssistant(self.index, unexpected_generation)
        self.assertEqual(assistant.respond("Teleportation?").action, "abstain")

    def test_general_speed_description_does_not_support_a_timed_estimate(self):
        def unexpected_generation(_):
            self.fail("The retrieved passages do not contain a duration.")

        assistant = RagAssistant(self.index, unexpected_generation)
        self.assertEqual(
            assistant.respond("How long will Accurate prefiltering take on my laptop?").action,
            "abstain",
        )


if __name__ == "__main__":
    unittest.main()
