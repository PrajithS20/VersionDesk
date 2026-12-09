import gzip
import json
import unittest
from collections import Counter

from index_full_manual import CHUNK_LIMIT, FULL_CORPUS_FILE, REVISIONS
from rag import ManualIndex, RagAssistant


class FullManualIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FULL_CORPUS_FILE, "rt", encoding="utf-8") as file:
            cls.corpus = json.load(file)
        cls.index = ManualIndex(cls.corpus["sections"])

    @classmethod
    def tearDownClass(cls):
        cls.index.db.close()

    def test_snapshot_matches_its_release_metadata(self):
        counts = Counter(section["version"] for section in self.corpus["sections"])
        for version, revision in REVISIONS.items():
            with self.subTest(version=version):
                metadata = self.corpus["versions"][version]
                self.assertEqual(metadata["revision"], revision)
                self.assertEqual(metadata["passages"], counts[version])
                sections = [section for section in self.corpus["sections"] if section["version"] == version]
                pages = {section["url"].partition("#")[0] for section in sections}
                self.assertEqual(len(pages), metadata["indexed_pages"])
                self.assertEqual(metadata["source_pages"] - len(pages), 1)
                for section in sections:
                    self.assertTrue(section["url"].startswith(f"https://docs.blender.org/manual/en/{version}/"))
                    self.assertIn(revision, section["source_url"])
                    self.assertGreater(len(section["text"]), 0)
                    self.assertLessEqual(len(section["text"]), CHUNK_LIMIT)

    def test_retrieval_matches_a_named_feature_and_selected_release(self):
        for question, version, suffix in (
            ("What does Clipping do in the Mirror modifier?", "4.2", "mirror.html#options"),
            ("What is the Profile Curve input on Curve to Mesh for?", "4.5", "curve_to_mesh.html#inputs"),
            ("What keyboard shortcut joins selected objects?", "4.2", "object/editing/join.html#join"),
        ):
            with self.subTest(question=question, version=version):
                matches = self.index.find(question, version)
                self.assertTrue(matches)
                self.assertTrue(all(section["version"] == version for section in matches))
                urls = {section["url"] for section in matches}
                self.assertEqual(len(matches), len(urls))
                self.assertTrue(any(url.endswith(suffix) for url in urls))

    def test_feature_title_controls_which_release_can_answer(self):
        def unexpected_generation(_):
            self.fail("The named node is outside the selected release's documentation.")

        assistant = RagAssistant(self.index, unexpected_generation)
        question = "What does the Set Mesh Normal node do?"
        self.assertEqual(assistant.respond(question, "4.2").action, "abstain")
        self.assertEqual(assistant.respond(question).action, "clarify_version")

    def test_direct_setting_description_precedes_general_overview(self):
        matches = self.index.find("What does Constant interpolation do between keyframes?", "4.2")
        self.assertTrue(matches[0]["url"].endswith("fcurves/properties.html#active-keyframe"))
